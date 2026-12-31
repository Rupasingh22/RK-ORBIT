from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_permission
from app.core.config import settings
from app.core.permissions import Permission, RoleName
from app.db.models import AuditLog, Role, User
from app.db.session import get_db
from app.services.audit import record_audit

router = APIRouter(prefix="/admin", tags=["Administration & Audit"])


class UpdateRoleRequest(BaseModel):
    role: RoleName


@router.get("/audit")
async def list_audit_logs(
    limit: int = Query(default=100, ge=1, le=500),
    action: str | None = Query(default=None),
    user: User = Depends(require_permission(Permission.AUDIT_READ)),
    db: AsyncSession = Depends(get_db),
) -> list[dict]:
    stmt = select(AuditLog).where(AuditLog.tenant_id == user.tenant_id)
    if action:
        stmt = stmt.where(AuditLog.action.ilike(f"%{action}%"))
    rows = (
        await db.execute(stmt.order_by(AuditLog.created_at.desc()).limit(limit))
    ).scalars().all()
    return [
        {
            "id": r.id,
            "actor_email": r.actor_email,
            "actor_role": r.actor_role,
            "action": r.action,
            "resource_type": r.resource_type,
            "resource_id": r.resource_id,
            "outcome": r.outcome,
            "details": r.details,
            "created_at": r.created_at.isoformat(),
        }
        for r in rows
    ]


@router.get("/users")
async def list_users(
    user: User = Depends(require_permission(Permission.USERS_MANAGE)),
    db: AsyncSession = Depends(get_db),
) -> list[dict]:
    rows = (
        await db.execute(select(User).where(User.tenant_id == user.tenant_id).order_by(User.created_at.desc()))
    ).scalars().all()
    return [
        {
            "id": u.id,
            "email": u.email,
            "full_name": u.full_name,
            "role": u.role,
            "is_active": u.is_active,
            "last_login_at": u.last_login_at.isoformat() if u.last_login_at else None,
        }
        for u in rows
    ]


@router.patch("/users/{user_id}/role")
async def update_user_role(
    user_id: str,
    payload: UpdateRoleRequest,
    admin: User = Depends(require_permission(Permission.USERS_MANAGE)),
    db: AsyncSession = Depends(get_db),
) -> dict:
    target = (
        await db.execute(select(User).where(User.id == user_id, User.tenant_id == admin.tenant_id))
    ).scalars().first()
    if not target:
        raise HTTPException(status_code=404, detail="User not found.")
    old_role = target.role
    target.role = payload.role.value
    await record_audit(
        db,
        tenant_id=admin.tenant_id,
        actor_id=admin.id,
        actor_email=admin.email,
        actor_role=admin.role,
        action="user.role_update",
        resource_type="user",
        resource_id=target.id,
        details={"old_role": old_role, "new_role": target.role},
    )
    await db.commit()
    return {"id": target.id, "email": target.email, "role": target.role}


@router.get("/roles")
async def list_roles(
    user: User = Depends(require_permission(Permission.AUDIT_READ)),
    db: AsyncSession = Depends(get_db),
) -> list[dict]:
    roles = (await db.execute(select(Role).order_by(Role.name))).scalars().all()
    return [{"id": r.id, "name": r.name, "description": r.description} for r in roles]


@router.get("/settings")
async def get_platform_settings(
    user: User = Depends(require_permission(Permission.ACCOUNTS_READ)),
) -> dict:
    return {
        "app_name": settings.app_name,
        "app_env": settings.app_env,
        "default_cloud_provider": settings.default_cloud_provider,
        "enable_live_aws": settings.enable_live_aws,
        "enable_production_writes": settings.enable_production_writes,
        "ai_provider_mode": settings.ai_provider_mode,
        "ai_llm_model": settings.ai_llm_model,
        "approval_default_ttl_minutes": settings.approval_default_ttl_minutes,
        "redis_enabled": settings.redis_enabled,
        "database_dialect": "postgresql" if settings.is_postgres else "sqlite",
    }
