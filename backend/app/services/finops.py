from collections import defaultdict
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Budget, CloudResource, CostRecord


async def compute_finops_summary(db: AsyncSession, tenant_id: str) -> dict:
    records = (
        await db.execute(select(CostRecord).where(CostRecord.tenant_id == tenant_id))
    ).scalars().all()
    resources = (
        await db.execute(select(CloudResource).where(CloudResource.tenant_id == tenant_id))
    ).scalars().all()
    budgets = (
        await db.execute(select(Budget).where(Budget.tenant_id == tenant_id))
    ).scalars().all()

    by_service: dict[str, float] = defaultdict(float)
    by_region: dict[str, float] = defaultdict(float)
    by_env: dict[str, float] = defaultdict(float)
    by_date: dict[str, float] = defaultdict(float)

    total_spend = 0.0
    data_sources: set[str] = set()
    for rec in records:
        amt = float(rec.amount_usd)
        total_spend += amt
        by_service[rec.service] += amt
        by_region[rec.region] += amt
        by_env[rec.environment_slug] += amt
        by_date[rec.usage_date] += amt
        data_sources.add(rec.data_source)

    daily_trend = [
        {"date": dt, "amount_usd": round(val, 2)}
        for dt, val in sorted(by_date.items())
    ]

    # Simple z-score/mean-deviation anomaly detection on daily trend
    anomalies: list[dict] = []
    if len(daily_trend) >= 5:
        values = [d["amount_usd"] for d in daily_trend]
        mean = sum(values) / len(values)
        variance = sum((v - mean) ** 2 for v in values) / len(values)
        std = variance**0.5
        threshold = mean + max(std * 1.6, mean * 0.2)
        for d in daily_trend:
            if d["amount_usd"] > threshold:
                pct = round(((d["amount_usd"] - mean) / mean) * 100, 1) if mean else 0.0
                anomalies.append(
                    {
                        "date": d["date"],
                        "amount_usd": d["amount_usd"],
                        "baseline_usd": round(mean, 2),
                        "deviation_pct": pct,
                        "severity": "high" if pct > 35 else "medium",
                        "reason": f"Daily spend was {pct}% above the rolling baseline (${mean:.2f}).",
                    }
                )

    # Idle resource identification
    idle_resources: list[dict] = []
    recommendations: list[dict] = []
    for res in resources:
        if res.cpu_util is not None and res.cpu_util < 10.0 and res.monthly_cost_usd >= 100:
            idle_resources.append(
                {
                    "resource_id": res.id,
                    "name": res.name,
                    "service": res.service,
                    "region": res.region,
                    "environment": res.environment_slug,
                    "cpu_util": res.cpu_util,
                    "memory_util": res.memory_util,
                    "monthly_cost_usd": res.monthly_cost_usd,
                    "data_source": res.data_source,
                }
            )
            est_saving = round(res.monthly_cost_usd * 0.6, 2)
            recommendations.append(
                {
                    "id": f"rec-idle-{res.id[:8]}",
                    "resource_id": res.id,
                    "resource_name": res.name,
                    "category": "rightsizing",
                    "title": f"Downsize or schedule-stop underutilized {res.service} ({res.name})",
                    "rationale": f"Average CPU utilization is {res.cpu_util}% in {res.environment_slug} environment.",
                    "estimated_monthly_savings_usd": est_saving,
                    "assumptions": "Assumes 60% savings from down-sizing one instance tier or off-hours scheduling in non-production.",
                    "confidence": "medium",
                    "data_source": res.data_source,
                }
            )
        if res.service == "S3" and res.tags.get("lifecycle_policy") == "missing":
            est_saving = round(res.monthly_cost_usd * 0.35, 2)
            recommendations.append(
                {
                    "id": f"rec-s3-{res.id[:8]}",
                    "resource_id": res.id,
                    "resource_name": res.name,
                    "category": "storage_tiering",
                    "title": f"Enable lifecycle tiering on S3 bucket {res.name}",
                    "rationale": "Bucket is tagged without a lifecycle policy and stores data in STANDARD tier.",
                    "estimated_monthly_savings_usd": est_saving,
                    "assumptions": "Assumes 35% of cold log objects transition to Glacier Instant Retrieval after 30 days.",
                    "confidence": "low",
                    "data_source": res.data_source,
                }
            )

    # Refresh budget spend view dynamically
    budget_items = []
    for b in budgets:
        spend = total_spend if b.environment_slug == "all" else by_env.get(b.environment_slug, 0.0)
        pct = round((spend / b.monthly_limit_usd) * 100, 1) if b.monthly_limit_usd > 0 else 0.0
        state = (
            "critical"
            if pct >= b.critical_threshold_pct
            else ("warning" if pct >= b.warning_threshold_pct else "ok")
        )
        budget_items.append(
            {
                "id": b.id,
                "name": b.name,
                "environment_slug": b.environment_slug,
                "monthly_limit_usd": b.monthly_limit_usd,
                "current_spend_usd": round(spend, 2),
                "utilization_pct": pct,
                "warning_threshold_pct": b.warning_threshold_pct,
                "critical_threshold_pct": b.critical_threshold_pct,
                "status": state,
                "data_source": b.data_source,
            }
        )

    total_est_savings = round(sum(r["estimated_monthly_savings_usd"] for r in recommendations), 2)
    return {
        "total_spend_usd": round(total_spend, 2),
        "currency": "USD",
        "data_source": "synthetic" if "synthetic" in data_sources or not data_sources else "provider",
        "by_service": [
            {"service": k, "amount_usd": round(v, 2)}
            for k, v in sorted(by_service.items(), key=lambda x: x[1], reverse=True)
        ],
        "by_region": [
            {"region": k, "amount_usd": round(v, 2)}
            for k, v in sorted(by_region.items(), key=lambda x: x[1], reverse=True)
        ],
        "by_environment": [
            {"environment": k, "amount_usd": round(v, 2)}
            for k, v in sorted(by_env.items(), key=lambda x: x[1], reverse=True)
        ],
        "daily_trend": daily_trend,
        "budgets": budget_items,
        "anomalies": anomalies,
        "idle_resources": idle_resources,
        "recommendations": recommendations,
        "estimated_monthly_savings_usd": total_est_savings,
    }
