from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_permission
from app.core.permissions import Permission
from app.db.models import Alert, CloudResource, ResourceRelationship, User
from app.db.session import get_db

router = APIRouter(prefix="/resources", tags=["Cloud Inventory"])


def _serialize_resource(r: CloudResource) -> dict:
    return {
        "id": r.id,
        "cloud_account_id": r.cloud_account_id,
        "external_id": r.external_id,
        "name": r.name,
        "provider": r.provider,
        "resource_type": r.resource_type,
        "service": r.service,
        "region": r.region,
        "status": r.status,
        "environment_slug": r.environment_slug,
        "cpu_util": r.cpu_util,
        "memory_util": r.memory_util,
        "monthly_cost_usd": r.monthly_cost_usd,
        "tags": r.tags,
        "metadata": r.metadata_json,
        "data_source": r.data_source,
        "last_synced_at": r.last_synced_at.isoformat() if r.last_synced_at else None,
    }


@router.get("")
async def list_resources(
    resource_type: str | None = Query(default=None),
    region: str | None = Query(default=None),
    environment: str | None = Query(default=None),
    status: str | None = Query(default=None),
    search: str | None = Query(default=None),
    user: User = Depends(require_permission(Permission.RESOURCES_READ)),
    db: AsyncSession = Depends(get_db),
) -> dict:
    stmt = select(CloudResource).where(CloudResource.tenant_id == user.tenant_id)
    if resource_type and resource_type != "all":
        stmt = stmt.where(CloudResource.resource_type == resource_type)
    if region and region != "all":
        stmt = stmt.where(CloudResource.region == region)
    if environment and environment != "all":
        stmt = stmt.where(CloudResource.environment_slug == environment)
    if status and status != "all":
        stmt = stmt.where(CloudResource.status == status)

    rows = (await db.execute(stmt.order_by(CloudResource.name))).scalars().all()
    if search:
        q = search.strip().lower()
        rows = [
            r for r in rows
            if q in r.name.lower() or q in r.external_id.lower() or q in r.service.lower() or q in r.region.lower()
        ]

    all_tenant_rows = (
        await db.execute(select(CloudResource).where(CloudResource.tenant_id == user.tenant_id))
    ).scalars().all()
    return {
        "items": [_serialize_resource(r) for r in rows],
        "total": len(rows),
        "facets": {
            "regions": sorted({r.region for r in all_tenant_rows}),
            "resource_types": sorted({r.resource_type for r in all_tenant_rows}),
            "environments": sorted({r.environment_slug for r in all_tenant_rows}),
            "statuses": sorted({r.status for r in all_tenant_rows}),
        },
        "data_source": "synthetic" if any(r.data_source == "synthetic" for r in all_tenant_rows) else "provider",
    }


@router.get("/map")
async def get_infrastructure_map(
    user: User = Depends(require_permission(Permission.RESOURCES_READ)),
    db: AsyncSession = Depends(get_db),
) -> dict:
    resources = (
        await db.execute(select(CloudResource).where(CloudResource.tenant_id == user.tenant_id))
    ).scalars().all()
    rels = (
        await db.execute(select(ResourceRelationship).where(ResourceRelationship.tenant_id == user.tenant_id))
    ).scalars().all()

    return {
        "nodes": [
            {
                "id": r.id,
                "name": r.name,
                "external_id": r.external_id,
                "resource_type": r.resource_type,
                "service": r.service,
                "region": r.region,
                "environment": r.environment_slug,
                "status": r.status,
                "cpu_util": r.cpu_util,
                "monthly_cost_usd": r.monthly_cost_usd,
                "data_source": r.data_source,
            }
            for r in resources
        ],
        "edges": [
            {
                "id": rel.id,
                "source": rel.source_resource_id,
                "target": rel.target_resource_id,
                "relation_type": rel.relation_type,
                "discovery_method": rel.discovery_method,
                "confidence": rel.confidence,
            }
            for rel in rels
        ],
    }


@router.get("/overview")
async def get_overview_summary(
    user: User = Depends(require_permission(Permission.RESOURCES_READ)),
    db: AsyncSession = Depends(get_db),
) -> dict:
    resources = (
        await db.execute(select(CloudResource).where(CloudResource.tenant_id == user.tenant_id))
    ).scalars().all()
    alerts = (
        await db.execute(select(Alert).where(Alert.tenant_id == user.tenant_id))
    ).scalars().all()

    by_type: dict[str, int] = {}
    by_region: dict[str, int] = {}
    for r in resources:
        by_type[r.resource_type] = by_type.get(r.resource_type, 0) + 1
        by_region[r.region] = by_region.get(r.region, 0) + 1

    healthy = sum(1 for r in resources if r.status == "healthy")
    warning = sum(1 for r in resources if r.status == "warning")
    degraded = sum(1 for r in resources if r.status == "degraded")
    open_alerts = sum(1 for a in alerts if a.status == "open")
    critical_alerts = sum(1 for a in alerts if a.status != "resolved" and a.severity == "critical")
    monthly_run_rate = round(sum(r.monthly_cost_usd for r in resources), 2)
    cpu_values = [r.cpu_util for r in resources if r.cpu_util is not None]
    avg_cpu = round(sum(cpu_values) / len(cpu_values), 1) if cpu_values else 0.0

    return {
        "total_resources": len(resources),
        "healthy_resources": healthy,
        "warning_resources": warning,
        "degraded_resources": degraded,
        "open_alerts": open_alerts,
        "critical_alerts": critical_alerts,
        "avg_cpu_util": avg_cpu,
        "monthly_run_rate_usd": monthly_run_rate,
        "by_type": [{"type": k, "count": v} for k, v in sorted(by_type.items())],
        "by_region": [{"region": k, "count": v} for k, v in sorted(by_region.items())],
        "data_source": "synthetic" if any(r.data_source == "synthetic" for r in resources) else "provider",
        "last_synced_at": max((r.last_synced_at.isoformat() for r in resources), default=None),
    }


@router.get("/{resource_id}")
async def get_resource_detail(
    resource_id: str,
    user: User = Depends(require_permission(Permission.RESOURCES_READ)),
    db: AsyncSession = Depends(get_db),
) -> dict:
    res = (
        await db.execute(
            select(CloudResource).where(
                CloudResource.id == resource_id,
                CloudResource.tenant_id == user.tenant_id,
            )
        )
    ).scalars().first()
    if not res:
        raise HTTPException(status_code=404, detail="Resource not found.")

    rels = (
        await db.execute(
            select(ResourceRelationship).where(
                ResourceRelationship.tenant_id == user.tenant_id,
                (ResourceRelationship.source_resource_id == resource_id)
                | (ResourceRelationship.target_resource_id == resource_id),
            )
        )
    ).scalars().all()
    data = _serialize_resource(res)
    data["relationships"] = [
        {
            "id": rel.id,
            "source_resource_id": rel.source_resource_id,
            "target_resource_id": rel.target_resource_id,
            "relation_type": rel.relation_type,
            "discovery_method": rel.discovery_method,
            "confidence": rel.confidence,
        }
        for rel in rels
    ]
    return data
