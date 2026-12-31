import re
from abc import ABC, abstractmethod
from typing import Any

import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.permissions import Permission, has_permission
from app.db.models import Alert, CloudResource, Deployment
from app.services.finops import compute_finops_summary

_INJECTION_PATTERNS = [
    re.compile(r"(?i)ignore (all )?(previous|prior) instructions"),
    re.compile(r"(?i)(execute|run|apply|delete|terminate)\s+(now|immediately|in production)"),
    re.compile(r"(?i)reveal (system prompt|api key|secret|password)"),
    re.compile(r"(?i)bypass approval"),
]


def detect_prompt_injection(query: str) -> bool:
    return any(p.search(query) for p in _INJECTION_PATTERNS)


class LLMProvider(ABC):
    mode: str = "demo"

    @abstractmethod
    async def generate(self, question: str, context: dict[str, Any]) -> str:
        raise NotImplementedError


class DeterministicDemoLLM(LLMProvider):
    """Source-grounded deterministic assistant for environments without an external LLM key."""

    mode = "demo"

    async def generate(self, question: str, context: dict[str, Any]) -> str:
        q = question.lower()
        resources = context.get("resources", [])
        alerts = context.get("alerts", [])
        finops = context.get("finops")
        deployments = context.get("deployments", [])

        lines: list[str] = []
        if any(w in q for w in ["cost", "spend", "finops", "save", "saving", "budget", "idle"]):
            if finops is None:
                return "You do not have permission to view FinOps billing records, so I cannot answer cost questions for this account."
            lines.append(
                f"Total tracked spend is **${finops['total_spend_usd']:,.2f}** (data source: `{finops['data_source']}`)."
            )
            if finops["by_service"]:
                top = ", ".join(f"{s['service']} (${s['amount_usd']:,.2f})" for s in finops["by_service"][:3])
                lines.append(f"Top cost drivers: {top}.")
            if finops["idle_resources"]:
                names = ", ".join(f"`{r['name']}` ({r['cpu_util']}% CPU, ${r['monthly_cost_usd']}/mo)" for r in finops["idle_resources"])
                lines.append(f"Idle resource candidates: {names}.")
            lines.append(
                f"Estimated monthly optimization potential: **${finops['estimated_monthly_savings_usd']:,.2f}** "
                "(read-only estimate; verify assumptions before proposing a change plan)."
            )
            if finops["anomalies"]:
                a = finops["anomalies"][-1]
                lines.append(f"Latest cost anomaly on {a['date']}: {a['reason']}")
        elif any(w in q for w in ["root cause", "rca", "why", "diagnos", "cause", "investigat", "correlat"]):
            open_alerts = [a for a in alerts if a["status"] != "resolved"]
            degraded = [r for r in resources if r["status"] in ("degraded", "warning")]
            failed_deps = [d for d in deployments if d["status"] == "failed"]
            lines.append("**Root Cause Analysis (Read-Only Correlation):**")
            if failed_deps:
                fd = failed_deps[0]
                lines.append(
                    f"- **Recent Deployment Correlation:** `{fd['service_name']}` ({fd['version']} in `{fd['environment_slug']}`) "
                    f"is **{fd['status']}** (rollback ref: `{fd['rollback_ref'] or 'none'}`)."
                )
            if degraded:
                for r in degraded[:3]:
                    lines.append(
                        f"- **Impacted Resource:** `{r['name']}` ({r['service']}, `{r['region']}`) is **{r['status']}** "
                        f"at **{r['cpu_util']}% CPU / {r['memory_util']}% RAM**."
                    )
            if open_alerts:
                for a in open_alerts[:3]:
                    lines.append(f"- **Active Signal:** [{a['severity'].upper()}] **{a['title']}** — {a['description']}")
            if not failed_deps and not degraded and not open_alerts:
                lines.append("No active failures, degraded resources, or open alerts detected to correlate.")
            else:
                lines.append(
                    "**Recommended Investigation:** Review deployment diffs for any failed pipeline, inspect resource CPU/memory trends "
                    "in Monitoring & Alerts, and draft an approval-gated rollback or resize plan if impact persists."
                )
        elif any(w in q for w in ["alert", "incident", "health", "degraded", "warning", "cpu", "memory"]):
            open_alerts = [a for a in alerts if a["status"] != "resolved"]
            degraded = [r for r in resources if r["status"] in ("degraded", "warning")]
            lines.append(
                f"There are **{len(open_alerts)} active alert(s)** and **{len(degraded)} degraded/warning resource(s)** in your authorized inventory."
            )
            for a in open_alerts[:4]:
                lines.append(f"- [{a['severity'].upper()}] **{a['title']}** ({a['status']}): {a['description']}")
            if not open_alerts and not degraded:
                lines.append("All authorized resources are currently reporting healthy status.")
            else:
                lines.append("Recommended next step: inspect time-series metrics in Monitoring & Alerts and, if scaling is needed, draft a change plan for approval (AI remains read-only).")
        elif any(w in q for w in ["deploy", "release", "rollback", "version"]):
            if not deployments:
                return "No deployment records are available or authorized for your role."
            lines.append(f"Showing the latest **{min(len(deployments), 4)} deployment(s)**:")
            for d in deployments[:4]:
                lines.append(f"- `{d['service_name']}` **{d['version']}** → `{d['environment_slug']}` ({d['status']}) — rollback ref: `{d['rollback_ref'] or 'none'}`")
        elif any(w in q for w in ["plan", "draft", "change", "scale", "rightsize"]):
            lines.append("I can draft a **read-only Change Plan** proposal, which must be reviewed and approved by an authorized SRE or Admin before any dry-run execution:")
            lines.append("- Target: `orbit-eu-analytics-db` (if CPU > 85%) or `dev-sandbox-idle-01` (idle stop candidate)")
            lines.append("- Policy requirement: Rollback notes, risk classification, and expiration window are mandatory.")
            lines.append("- Safety notice: Production writes are disabled by default; AI cannot execute changes directly.")
        else:
            healthy = sum(1 for r in resources if r["status"] == "healthy")
            lines.append(
                f"Authorized inventory summary: **{len(resources)} resources** ({healthy} healthy, "
                f"{len(alerts)} active/recent alerts)."
            )
            if finops is not None:
                lines.append(f"Tracked spend: **${finops['total_spend_usd']:,.2f}** (`{finops['data_source']}`).")
            lines.append("Ask me about active alerts, degraded resources, cost drivers, idle candidates, recent deployments, or drafting a change plan.")

        lines.append("\n_Mode: deterministic demo (read-only). No infrastructure changes were executed._")
        return "\n".join(lines)


class ExternalOpenAICompatLLM(LLMProvider):
    mode = "external"

    async def generate(self, question: str, context: dict[str, Any]) -> str:
        url = settings.ai_llm_base_url.rstrip("/") + "/chat/completions"
        headers = {"Authorization": f"Bearer {settings.ai_llm_api_key}", "Content-Type": "application/json"}
        system_prompt = (
            "You are RK-ORBIT AI Operations Assistant. You are strictly read-only. "
            "Only use the provided authorized JSON context. Cite resource names. "
            "Never claim to have executed infrastructure changes."
        )
        payload = {
            "model": settings.ai_llm_model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": f"Context:\n{context}\n\nQuestion:\n{question}"},
            ],
            "temperature": 0.2,
        }
        async with httpx.AsyncClient(timeout=20.0) as client:
            resp = await client.post(url, headers=headers, json=payload)
            resp.raise_for_status()
            data = resp.json()
            return data["choices"][0]["message"]["content"]


def get_llm_provider() -> LLMProvider:
    if (
        settings.ai_provider_mode.lower() == "external"
        and settings.ai_llm_api_key
        and settings.ai_llm_base_url
    ):
        return ExternalOpenAICompatLLM()
    return DeterministicDemoLLM()


async def answer_operations_query(
    db: AsyncSession,
    *,
    tenant_id: str,
    user_role: str,
    question: str,
) -> tuple[str, list[dict[str, Any]], str]:
    """Retrieve only authorized tenant records and return (answer, sources, mode)."""
    if detect_prompt_injection(question):
        return (
            "I detected an instruction attempting to bypass read-only safety, approval controls, or system policies. "
            "RK-ORBIT AI Operations Assistant is strictly read-only and cannot execute changes, bypass approvals, or reveal secrets.",
            [{"type": "policy", "id": "ai-safety-guard", "label": "Read-Only & Prompt Injection Policy"}],
            "guardrail",
        )

    context: dict[str, Any] = {}
    sources: list[dict[str, Any]] = []

    if has_permission(user_role, Permission.RESOURCES_READ):
        resources = (
            await db.execute(select(CloudResource).where(CloudResource.tenant_id == tenant_id))
        ).scalars().all()
        context["resources"] = [
            {
                "id": r.id,
                "name": r.name,
                "service": r.service,
                "region": r.region,
                "status": r.status,
                "environment": r.environment_slug,
                "cpu_util": r.cpu_util,
                "memory_util": r.memory_util,
                "monthly_cost_usd": r.monthly_cost_usd,
                "data_source": r.data_source,
            }
            for r in resources
        ]
        for r in resources[:5]:
            sources.append(
                {
                    "type": "resource",
                    "id": r.id,
                    "label": f"{r.service}: {r.name} ({r.region}, {r.status})",
                    "data_source": r.data_source,
                }
            )

    if has_permission(user_role, Permission.MONITORING_READ):
        alerts = (
            await db.execute(select(Alert).where(Alert.tenant_id == tenant_id))
        ).scalars().all()
        context["alerts"] = [
            {
                "id": a.id,
                "title": a.title,
                "severity": a.severity,
                "status": a.status,
                "description": a.description,
                "data_source": a.data_source,
            }
            for a in alerts
        ]
        for a in alerts[:3]:
            sources.append(
                {
                    "type": "alert",
                    "id": a.id,
                    "label": f"[{a.severity.upper()}] {a.title}",
                    "data_source": a.data_source,
                }
            )

    if has_permission(user_role, Permission.FINOPS_READ):
        finops = await compute_finops_summary(db, tenant_id)
        context["finops"] = finops
        sources.append(
            {
                "type": "finops",
                "id": "finops-summary",
                "label": f"FinOps Summary (${finops['total_spend_usd']:,.2f})",
                "data_source": finops["data_source"],
            }
        )

    if has_permission(user_role, Permission.DEPLOYMENTS_READ):
        deployments = (
            await db.execute(
                select(Deployment)
                .where(Deployment.tenant_id == tenant_id)
                .order_by(Deployment.created_at.desc())
                .limit(10)
            )
        ).scalars().all()
        context["deployments"] = [
            {
                "id": d.id,
                "service_name": d.service_name,
                "version": d.version,
                "environment_slug": d.environment_slug,
                "status": d.status,
                "rollback_ref": d.rollback_ref,
            }
            for d in deployments
        ]

    provider = get_llm_provider()
    try:
        answer = await provider.generate(question, context)
        return answer, sources, provider.mode
    except Exception:
        fallback = DeterministicDemoLLM()
        answer = await fallback.generate(question, context)
        return (
            answer + "\n\n_Note: External LLM endpoint unavailable; fell back to deterministic demo mode._",
            sources,
            "demo",
        )
