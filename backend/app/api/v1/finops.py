from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_permission
from app.core.permissions import Permission
from app.db.models import Budget, User
from app.db.session import get_db
from app.services.audit import record_audit
from app.services.finops import compute_finops_summary

router = APIRouter(prefix="/finops", tags=["Cost & FinOps"])


class CreateBudgetRequest(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    environment_slug: str = "all"
    monthly_limit_usd: float = Field(gt=0)
    warning_threshold_pct: float = Field(default=80.0, gt=0, le=100)
    critical_threshold_pct: float = Field(default=100.0, gt=0, le=200)


@router.get("/summary")
async def get_finops_summary(
    user: User = Depends(require_permission(Permission.FINOPS_READ)),
    db: AsyncSession = Depends(get_db),
) -> dict:
    return await compute_finops_summary(db, user.tenant_id)


@router.post("/budgets", status_code=status.HTTP_201_CREATED)
async def create_budget(
    payload: CreateBudgetRequest,
    user: User = Depends(require_permission(Permission.BUDGETS_WRITE)),
    db: AsyncSession = Depends(get_db),
) -> dict:
    budget = Budget(
        tenant_id=user.tenant_id,
        name=payload.name,
        environment_slug=payload.environment_slug,
        monthly_limit_usd=payload.monthly_limit_usd,
        warning_threshold_pct=payload.warning_threshold_pct,
        critical_threshold_pct=payload.critical_threshold_pct,
        data_source="synthetic",
    )
    db.add(budget)
    await db.flush()
    await record_audit(
        db,
        tenant_id=user.tenant_id,
        actor_id=user.id,
        actor_email=user.email,
        actor_role=user.role,
        action="budget.create",
        resource_type="budget",
        resource_id=budget.id,
        details={"monthly_limit_usd": payload.monthly_limit_usd, "environment": payload.environment_slug},
    )
    await db.commit()
    return {
        "id": budget.id,
        "name": budget.name,
        "environment_slug": budget.environment_slug,
        "monthly_limit_usd": budget.monthly_limit_usd,
        "warning_threshold_pct": budget.warning_threshold_pct,
        "critical_threshold_pct": budget.critical_threshold_pct,
    }
