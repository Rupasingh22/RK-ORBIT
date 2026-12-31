from datetime import datetime, timezone
from typing import Any

from app.core.config import settings
from app.db.models import ChangePlan


def evaluate_policy_checks(
    *,
    environment_slug: str,
    action_type: str,
    rollback_notes: str,
    source: str,
) -> tuple[str, list[dict[str, Any]]]:
    checks: list[dict[str, Any]] = []
    risk = "low"

    is_prod = environment_slug.lower() in ("prod", "production")
    if is_prod:
        risk = "high" if action_type in ("resize_instance", "update_policy", "stop_idle") else "medium"
        checks.append(
            {
                "rule": "production_writes_gate",
                "passed": True,
                "severity": "info",
                "message": (
                    "Production live writes are DISABLED by default; only dry-run sandbox execution is allowed."
                    if not settings.enable_production_writes
                    else "Production writes enabled via environment configuration."
                ),
            }
        )
    else:
        checks.append(
            {
                "rule": "non_prod_target",
                "passed": True,
                "severity": "info",
                "message": f"Target environment '{environment_slug}' is non-production.",
            }
        )

    has_rollback = len((rollback_notes or "").strip()) >= 10
    checks.append(
        {
            "rule": "rollback_notes_required",
            "passed": has_rollback,
            "severity": "high" if not has_rollback else "info",
            "message": (
                "Rollback notes meet minimum verification detail."
                if has_rollback
                else "Rollback notes should describe a concrete reversal step (min 10 chars)."
            ),
        }
    )

    if source == "ai_draft":
        checks.append(
            {
                "rule": "ai_requires_human_approval",
                "passed": True,
                "severity": "warning",
                "message": "AI-drafted change plans require explicit human SRE/Admin approval before dry-run.",
            }
        )

    return risk, checks


def check_and_mark_expired(plan: ChangePlan) -> bool:
    exp = plan.expires_at
    if exp.tzinfo is None:
        exp = exp.replace(tzinfo=timezone.utc)
    if plan.status in ("pending", "approved") and datetime.now(timezone.utc) > exp:
        plan.status = "expired"
        return True
    return False
