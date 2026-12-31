from typing import Any
from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_permission
from app.core.permissions import Permission
from app.db.models import InfrastructureTemplate, User
from app.db.session import get_db
from app.services.audit import record_audit
from app.services.templates import validate_template_body

router = APIRouter(prefix="/templates", tags=["Infrastructure Templates"])


class CreateTemplateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    category: str = "compute"
    provider: str = "aws"
    version: str = "1.0.0"
    description: str = ""
    template_body: dict[str, Any]


@router.get("")
async def list_templates(
    user: User = Depends(require_permission(Permission.TEMPLATES_READ)),
    db: AsyncSession = Depends(get_db),
) -> list[dict]:
    rows = (
        await db.execute(
            select(InfrastructureTemplate)
            .where(InfrastructureTemplate.tenant_id == user.tenant_id)
            .order_by(InfrastructureTemplate.created_at.desc())
        )
    ).scalars().all()
    return [
        {
            "id": t.id,
            "name": t.name,
            "category": t.category,
            "provider": t.provider,
            "version": t.version,
            "description": t.description,
            "content_format": t.content_format,
            "template_body": t.template_body,
            "is_valid": t.is_valid,
            "validation_errors": t.validation_errors,
            "created_by": t.created_by,
            "created_at": t.created_at.isoformat(),
        }
        for t in rows
    ]


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_template(
    payload: CreateTemplateRequest,
    user: User = Depends(require_permission(Permission.TEMPLATES_WRITE)),
    db: AsyncSession = Depends(get_db),
) -> dict:
    is_valid, errors = validate_template_body(payload.template_body)
    tpl = InfrastructureTemplate(
        tenant_id=user.tenant_id,
        name=payload.name,
        category=payload.category,
        provider=payload.provider,
        version=payload.version,
        description=payload.description,
        content_format="json",
        template_body=payload.template_body,
        is_valid=is_valid,
        validation_errors=errors,
        created_by=user.email,
    )
    db.add(tpl)
    await db.flush()
    await record_audit(
        db,
        tenant_id=user.tenant_id,
        actor_id=user.id,
        actor_email=user.email,
        actor_role=user.role,
        action="template.create",
        resource_type="infrastructure_template",
        resource_id=tpl.id,
        details={"is_valid": is_valid, "error_count": len(errors)},
    )
    await db.commit()
    return {
        "id": tpl.id,
        "name": tpl.name,
        "category": tpl.category,
        "version": tpl.version,
        "is_valid": tpl.is_valid,
        "validation_errors": tpl.validation_errors,
        "template_body": tpl.template_body,
    }


@router.post("/validate")
async def validate_template(
    payload: dict[str, Any],
    user: User = Depends(require_permission(Permission.TEMPLATES_READ)),
) -> dict:
    is_valid, errors = validate_template_body(payload)
    return {"is_valid": is_valid, "errors": errors}
