from typing import Any
from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_permission
from app.core.permissions import Permission
from app.db.models import Deployment, User
from app.db.session import get_db
from app.services.audit import record_audit

router = APIRouter(prefix="/deployments", tags=["Deployments"])


class CreateDeploymentRequest(BaseModel):
    service_name: str = Field(min_length=2, max_length=120)
    version: str = Field(min_length=1, max_length=64)
    environment_slug: str = "staging"
    rollback_ref: str | None = None
    commit_sha: str | None = None
    change_summary: str = ""
    status: str = Field(default="succeeded", pattern="^(succeeded|failed|running|rolled_back)$")
    config_snapshot: dict[str, Any] = Field(default_factory=dict)


@router.get("")
async def list_deployments(
    user: User = Depends(require_permission(Permission.DEPLOYMENTS_READ)),
    db: AsyncSession = Depends(get_db),
) -> list[dict]:
    rows = (
        await db.execute(
            select(Deployment)
            .where(Deployment.tenant_id == user.tenant_id)
            .order_by(Deployment.created_at.desc())
        )
    ).scalars().all()
    return [
        {
            "id": d.id,
            "service_name": d.service_name,
            "version": d.version,
            "environment_slug": d.environment_slug,
            "status": d.status,
            "deployed_by": d.deployed_by,
            "rollback_ref": d.rollback_ref,
            "commit_sha": d.commit_sha,
            "change_summary": d.change_summary,
            "config_snapshot": d.config_snapshot,
            "data_source": d.data_source,
            "created_at": d.created_at.isoformat(),
        }
        for d in rows
    ]


@router.post("", status_code=status.HTTP_201_CREATED)
async def record_deployment(
    payload: CreateDeploymentRequest,
    user: User = Depends(require_permission(Permission.DEPLOYMENTS_WRITE)),
    db: AsyncSession = Depends(get_db),
) -> dict:
    dep = Deployment(
        tenant_id=user.tenant_id,
        service_name=payload.service_name,
        version=payload.version,
        environment_slug=payload.environment_slug,
        status=payload.status,
        deployed_by=user.email,
        rollback_ref=payload.rollback_ref,
        commit_sha=payload.commit_sha,
        change_summary=payload.change_summary,
        config_snapshot=payload.config_snapshot,
        data_source="user_recorded",
    )
    db.add(dep)
    await db.flush()
    await record_audit(
        db,
        tenant_id=user.tenant_id,
        actor_id=user.id,
        actor_email=user.email,
        actor_role=user.role,
        action="deployment.record",
        resource_type="deployment",
        resource_id=dep.id,
        details={"service": dep.service_name, "version": dep.version, "env": dep.environment_slug},
    )
    await db.commit()
    return {
        "id": dep.id,
        "service_name": dep.service_name,
        "version": dep.version,
        "environment_slug": dep.environment_slug,
        "status": dep.status,
        "deployed_by": dep.deployed_by,
        "rollback_ref": dep.rollback_ref,
        "created_at": dep.created_at.isoformat(),
    }
