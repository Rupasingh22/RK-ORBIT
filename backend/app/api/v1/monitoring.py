from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_permission
from app.core.permissions import Permission
from app.db.models import Alert, AlertRule, CloudResource, MetricPoint, User
from app.db.session import get_db
from app.services.audit import record_audit
from app.services.monitoring import collect_synthetic_metrics, get_worker_status

router = APIRouter(prefix="/monitoring", tags=["Monitoring & Alerts"])


class CreateAlertRuleRequest(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    metric_name: str = Field(default="cpu_percent")
    operator: str = Field(default=">", pattern="^(>|>=|<|<=)$")
    threshold: float
    severity: str = Field(default="warning", pattern="^(critical|high|warning|info)$")
    resource_type: str | None = None


class AssignAlertRequest(BaseModel):
    assigned_to: str = Field(min_length=2, max_length=120)


class ResolveAlertRequest(BaseModel):
    resolution_note: str | None = Field(default=None, max_length=500)


@router.get("/worker-status")
async def worker_status(
    user: User = Depends(require_permission(Permission.MONITORING_READ)),
) -> dict:
    return get_worker_status()


@router.post("/collect")
async def trigger_collection(
    user: User = Depends(require_permission(Permission.ALERTS_MANAGE)),
    db: AsyncSession = Depends(get_db),
) -> dict:
    count = await collect_synthetic_metrics(db, user.tenant_id, points_per_resource=1)
    await db.commit()
    return {"collected_points": count, "worker": get_worker_status()}


@router.get("/metrics")
async def query_metrics(
    resource_id: str | None = Query(default=None),
    metric_name: str = Query(default="cpu_percent"),
    limit: int = Query(default=60, ge=1, le=300),
    user: User = Depends(require_permission(Permission.MONITORING_READ)),
    db: AsyncSession = Depends(get_db),
) -> dict:
    stmt = select(MetricPoint).where(
        MetricPoint.tenant_id == user.tenant_id,
        MetricPoint.metric_name == metric_name,
    )
    if resource_id:
        stmt = stmt.where(MetricPoint.resource_id == resource_id)

    points = (
        await db.execute(stmt.order_by(MetricPoint.timestamp.asc()).limit(limit))
    ).scalars().all()
    resources = (
        await db.execute(select(CloudResource).where(CloudResource.tenant_id == user.tenant_id))
    ).scalars().all()
    res_names = {r.id: r.name for r in resources}

    return {
        "metric_name": metric_name,
        "unit": points[0].unit if points else "%",
        "data_source": points[0].data_source if points else "synthetic",
        "points": [
            {
                "timestamp": p.timestamp.isoformat(),
                "resource_id": p.resource_id,
                "resource_name": res_names.get(p.resource_id, p.resource_id),
                "value": p.value,
                "unit": p.unit,
                "data_source": p.data_source,
            }
            for p in points
        ],
    }


@router.get("/rules")
async def list_rules(
    user: User = Depends(require_permission(Permission.MONITORING_READ)),
    db: AsyncSession = Depends(get_db),
) -> list[dict]:
    rules = (
        await db.execute(select(AlertRule).where(AlertRule.tenant_id == user.tenant_id))
    ).scalars().all()
    return [
        {
            "id": r.id,
            "name": r.name,
            "metric_name": r.metric_name,
            "operator": r.operator,
            "threshold": r.threshold,
            "severity": r.severity,
            "resource_type": r.resource_type,
            "enabled": r.enabled,
        }
        for r in rules
    ]


@router.post("/rules", status_code=status.HTTP_201_CREATED)
async def create_rule(
    payload: CreateAlertRuleRequest,
    user: User = Depends(require_permission(Permission.ALERTS_MANAGE)),
    db: AsyncSession = Depends(get_db),
) -> dict:
    rule = AlertRule(
        tenant_id=user.tenant_id,
        name=payload.name,
        metric_name=payload.metric_name,
        operator=payload.operator,
        threshold=payload.threshold,
        severity=payload.severity,
        resource_type=payload.resource_type,
        enabled=True,
    )
    db.add(rule)
    await db.flush()
    await record_audit(
        db,
        tenant_id=user.tenant_id,
        actor_id=user.id,
        actor_email=user.email,
        actor_role=user.role,
        action="alert_rule.create",
        resource_type="alert_rule",
        resource_id=rule.id,
        details={"threshold": payload.threshold, "severity": payload.severity},
    )
    await db.commit()
    return {
        "id": rule.id,
        "name": rule.name,
        "metric_name": rule.metric_name,
        "operator": rule.operator,
        "threshold": rule.threshold,
        "severity": rule.severity,
        "resource_type": rule.resource_type,
        "enabled": rule.enabled,
    }


@router.get("/alerts")
async def list_alerts(
    status_filter: str | None = Query(default=None, alias="status"),
    user: User = Depends(require_permission(Permission.MONITORING_READ)),
    db: AsyncSession = Depends(get_db),
) -> list[dict]:
    stmt = select(Alert).where(Alert.tenant_id == user.tenant_id)
    if status_filter and status_filter != "all":
        stmt = stmt.where(Alert.status == status_filter)
    alerts = (await db.execute(stmt.order_by(Alert.created_at.desc()))).scalars().all()
    return [
        {
            "id": a.id,
            "resource_id": a.resource_id,
            "title": a.title,
            "description": a.description,
            "severity": a.severity,
            "status": a.status,
            "metric_name": a.metric_name,
            "metric_value": a.metric_value,
            "threshold_value": a.threshold_value,
            "assigned_to": a.assigned_to,
            "acknowledged_by": a.acknowledged_by,
            "resolved_by": a.resolved_by,
            "acknowledged_at": a.acknowledged_at.isoformat() if a.acknowledged_at else None,
            "resolved_at": a.resolved_at.isoformat() if a.resolved_at else None,
            "data_source": a.data_source,
            "created_at": a.created_at.isoformat(),
        }
        for a in alerts
    ]


@router.post("/alerts/{alert_id}/acknowledge")
async def acknowledge_alert(
    alert_id: str,
    user: User = Depends(require_permission(Permission.ALERTS_MANAGE)),
    db: AsyncSession = Depends(get_db),
) -> dict:
    alert = (
        await db.execute(select(Alert).where(Alert.id == alert_id, Alert.tenant_id == user.tenant_id))
    ).scalars().first()
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found.")
    alert.status = "acknowledged"
    alert.acknowledged_by = user.email
    alert.acknowledged_at = datetime.now(timezone.utc)
    if not alert.assigned_to:
        alert.assigned_to = user.email
    await record_audit(
        db,
        tenant_id=user.tenant_id,
        actor_id=user.id,
        actor_email=user.email,
        actor_role=user.role,
        action="alert.acknowledge",
        resource_type="alert",
        resource_id=alert.id,
    )
    await db.commit()
    return {"id": alert.id, "status": alert.status, "acknowledged_by": alert.acknowledged_by}


@router.post("/alerts/{alert_id}/resolve")
async def resolve_alert(
    alert_id: str,
    payload: ResolveAlertRequest | None = None,
    user: User = Depends(require_permission(Permission.ALERTS_MANAGE)),
    db: AsyncSession = Depends(get_db),
) -> dict:
    alert = (
        await db.execute(select(Alert).where(Alert.id == alert_id, Alert.tenant_id == user.tenant_id))
    ).scalars().first()
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found.")
    alert.status = "resolved"
    alert.resolved_by = user.email
    alert.resolved_at = datetime.now(timezone.utc)
    note = payload.resolution_note.strip() if payload and payload.resolution_note else None
    if note:
        alert.description = f"{alert.description}\n[Resolution Note: {note}]"
    await record_audit(
        db,
        tenant_id=user.tenant_id,
        actor_id=user.id,
        actor_email=user.email,
        actor_role=user.role,
        action="alert.resolve",
        resource_type="alert",
        resource_id=alert.id,
        details={"resolution_note": note} if note else None,
    )
    await db.commit()
    return {
        "id": alert.id,
        "status": alert.status,
        "resolved_by": alert.resolved_by,
        "resolution_note": note,
    }


@router.post("/alerts/{alert_id}/assign")
async def assign_alert(
    alert_id: str,
    payload: AssignAlertRequest,
    user: User = Depends(require_permission(Permission.ALERTS_MANAGE)),
    db: AsyncSession = Depends(get_db),
) -> dict:
    alert = (
        await db.execute(select(Alert).where(Alert.id == alert_id, Alert.tenant_id == user.tenant_id))
    ).scalars().first()
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found.")
    alert.assigned_to = payload.assigned_to
    await db.commit()
    return {"id": alert.id, "assigned_to": alert.assigned_to}
