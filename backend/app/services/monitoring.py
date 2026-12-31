import math
from datetime import datetime, timedelta, timezone
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Alert, AlertRule, CloudResource, MetricPoint

_WORKER_STATE: dict[str, object] = {
    "status": "ready",
    "last_collection_at": None,
    "last_points_collected": 0,
    "last_error": None,
    "mode": "synthetic-fixture",
}


def get_worker_status() -> dict[str, object]:
    return dict(_WORKER_STATE)


def _compare(value: float, op: str, threshold: float) -> bool:
    if op == ">":
        return value > threshold
    if op == ">=":
        return value >= threshold
    if op == "<":
        return value < threshold
    if op == "<=":
        return value <= threshold
    return False


async def collect_synthetic_metrics(db: AsyncSession, tenant_id: str, points_per_resource: int = 1) -> int:
    """Collect a deterministic synthetic metric sample and evaluate alert rules."""
    resources = (
        await db.execute(select(CloudResource).where(CloudResource.tenant_id == tenant_id))
    ).scalars().all()
    rules = (
        await db.execute(
            select(AlertRule).where(AlertRule.tenant_id == tenant_id, AlertRule.enabled.is_(True))
        )
    ).scalars().all()

    now = datetime.now(timezone.utc)
    collected = 0

    for idx, res in enumerate(resources):
        if res.cpu_util is None and res.memory_util is None:
            continue
        for step in range(points_per_resource):
            ts = now - timedelta(minutes=step * 15)
            wave = math.sin((idx + step) * 0.7) * 4.5
            if res.cpu_util is not None:
                cpu = round(max(1.0, min(99.0, res.cpu_util + wave)), 1)
                db.add(
                    MetricPoint(
                        tenant_id=tenant_id,
                        resource_id=res.id,
                        metric_name="cpu_percent",
                        value=cpu,
                        unit="%",
                        data_source=res.data_source,
                        timestamp=ts,
                    )
                )
                collected += 1
                if step == 0:
                    await _evaluate_rules(db, tenant_id, res, "cpu_percent", cpu, rules)
            if res.memory_util is not None:
                mem = round(max(5.0, min(99.0, res.memory_util + wave * 0.6)), 1)
                db.add(
                    MetricPoint(
                        tenant_id=tenant_id,
                        resource_id=res.id,
                        metric_name="memory_percent",
                        value=mem,
                        unit="%",
                        data_source=res.data_source,
                        timestamp=ts,
                    )
                )
                collected += 1
                if step == 0:
                    await _evaluate_rules(db, tenant_id, res, "memory_percent", mem, rules)

            avail = 99.2 if res.status == "degraded" else 99.98
            db.add(
                MetricPoint(
                    tenant_id=tenant_id,
                    resource_id=res.id,
                    metric_name="availability_percent",
                    value=avail,
                    unit="%",
                    data_source=res.data_source,
                    timestamp=ts,
                )
            )
            collected += 1

    await db.flush()
    _WORKER_STATE["status"] = "healthy"
    _WORKER_STATE["last_collection_at"] = now.isoformat()
    _WORKER_STATE["last_points_collected"] = collected
    _WORKER_STATE["last_error"] = None
    return collected


async def _evaluate_rules(
    db: AsyncSession,
    tenant_id: str,
    res: CloudResource,
    metric_name: str,
    value: float,
    rules: list[AlertRule],
) -> None:
    for rule in rules:
        if rule.metric_name != metric_name:
            continue
        if rule.resource_type and rule.resource_type != res.resource_type:
            continue
        if not _compare(value, rule.operator, rule.threshold):
            continue
        existing = (
            await db.execute(
                select(Alert).where(
                    Alert.tenant_id == tenant_id,
                    Alert.rule_id == rule.id,
                    Alert.resource_id == res.id,
                    Alert.status.in_(["open", "acknowledged"]),
                )
            )
        ).scalars().first()
        if not existing:
            db.add(
                Alert(
                    tenant_id=tenant_id,
                    rule_id=rule.id,
                    resource_id=res.id,
                    title=f"{rule.name}: {res.name}",
                    description=(
                        f"{metric_name} reached {value}% on {res.name} ({res.region}), "
                        f"breaching rule threshold ({rule.operator} {rule.threshold}%)."
                    ),
                    severity=rule.severity,
                    status="open",
                    metric_name=metric_name,
                    metric_value=value,
                    threshold_value=rule.threshold,
                    data_source=res.data_source,
                )
            )
