from datetime import datetime, timedelta, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_permission
from app.core.config import settings
from app.core.permissions import Permission
from app.db.models import Approval, ChangePlan, User
from app.db.session import get_db
from app.services.approvals import check_and_mark_expired, evaluate_policy_checks
from app.services.audit import record_audit

router = APIRouter(prefix="/approvals", tags=["Approvals & Change Center"])


class CreateChangePlanRequest(BaseModel):
    title: str = Field(min_length=4, max_length=200)
    description: str = ""
    target_resource_id: str | None = None
    target_resource_name: str = Field(min_length=2, max_length=160)
    environment_slug: str = "staging"
    action_type: str = "resize_instance"
    proposed_params: dict[str, Any] = Field(default_factory=dict)
    impact_preview: str = ""
    rollback_notes: str = Field(min_length=10, max_length=1000)
    source: str = Field(default="manual", pattern="^(manual|ai_draft)$")
    ttl_minutes: int | None = Field(default=None, ge=5, le=10080)


class DecisionRequest(BaseModel):
    comment: str = ""


def _serialize_plan(p: ChangePlan, approvals: list[Approval]) -> dict:
    return {
        "id": p.id,
        "title": p.title,
        "description": p.description,
        "target_resource_id": p.target_resource_id,
        "target_resource_name": p.target_resource_name,
        "environment_slug": p.environment_slug,
        "action_type": p.action_type,
        "proposed_params": p.proposed_params,
        "impact_preview": p.impact_preview,
        "risk_level": p.risk_level,
        "rollback_notes": p.rollback_notes,
        "policy_checks": p.policy_checks,
        "status": p.status,
        "source": p.source,
        "requested_by": p.requested_by,
        "expires_at": p.expires_at.isoformat(),
        "dry_run_result": p.dry_run_result,
        "executed_at": p.executed_at.isoformat() if p.executed_at else None,
        "created_at": p.created_at.isoformat(),
        "approvals": [
            {
                "id": a.id,
                "reviewer_email": a.reviewer_email,
                "reviewer_role": a.reviewer_role,
                "decision": a.decision,
                "comment": a.comment,
                "decided_at": a.decided_at.isoformat(),
            }
            for a in approvals
        ],
    }


@router.get("/plans")
async def list_change_plans(
    user: User = Depends(require_permission(Permission.CHANGES_READ)),
    db: AsyncSession = Depends(get_db),
) -> list[dict]:
    plans = (
        await db.execute(
            select(ChangePlan)
            .where(ChangePlan.tenant_id == user.tenant_id)
            .order_by(ChangePlan.created_at.desc())
        )
    ).scalars().all()
    changed = False
    for p in plans:
        if check_and_mark_expired(p):
            changed = True
    if changed:
        await db.commit()

    approvals = (
        await db.execute(select(Approval).where(Approval.tenant_id == user.tenant_id))
    ).scalars().all()
    by_plan: dict[str, list[Approval]] = {}
    for a in approvals:
        by_plan.setdefault(a.change_plan_id, []).append(a)

    return [_serialize_plan(p, by_plan.get(p.id, [])) for p in plans]


@router.post("/plans", status_code=status.HTTP_201_CREATED)
async def create_change_plan(
    payload: CreateChangePlanRequest,
    user: User = Depends(require_permission(Permission.CHANGES_PROPOSE)),
    db: AsyncSession = Depends(get_db),
) -> dict:
    risk, checks = evaluate_policy_checks(
        environment_slug=payload.environment_slug,
        action_type=payload.action_type,
        rollback_notes=payload.rollback_notes,
        source=payload.source,
    )
    ttl = payload.ttl_minutes or settings.approval_default_ttl_minutes
    plan = ChangePlan(
        tenant_id=user.tenant_id,
        title=payload.title,
        description=payload.description,
        target_resource_id=payload.target_resource_id,
        target_resource_name=payload.target_resource_name,
        environment_slug=payload.environment_slug,
        action_type=payload.action_type,
        proposed_params=payload.proposed_params,
        impact_preview=payload.impact_preview,
        risk_level=risk,
        rollback_notes=payload.rollback_notes,
        policy_checks=checks,
        status="pending",
        source=payload.source,
        requested_by=user.email,
        expires_at=datetime.now(timezone.utc) + timedelta(minutes=ttl),
    )
    db.add(plan)
    await db.flush()
    await record_audit(
        db,
        tenant_id=user.tenant_id,
        actor_id=user.id,
        actor_email=user.email,
        actor_role=user.role,
        action="change_plan.create",
        resource_type="change_plan",
        resource_id=plan.id,
        details={"risk": risk, "env": plan.environment_slug, "source": plan.source},
    )
    await db.commit()
    return _serialize_plan(plan, [])


@router.post("/plans/{plan_id}/approve")
async def approve_plan(
    plan_id: str,
    payload: DecisionRequest,
    user: User = Depends(require_permission(Permission.CHANGES_APPROVE)),
    db: AsyncSession = Depends(get_db),
) -> dict:
    plan = (
        await db.execute(
            select(ChangePlan).where(ChangePlan.id == plan_id, ChangePlan.tenant_id == user.tenant_id)
        )
    ).scalars().first()
    if not plan:
        raise HTTPException(status_code=404, detail="Change plan not found.")
    if check_and_mark_expired(plan):
        await db.commit()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Change plan has expired and cannot be approved.")
    if plan.status != "pending":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=f"Plan is '{plan.status}', not 'pending'.")

    approval = Approval(
        tenant_id=user.tenant_id,
        change_plan_id=plan.id,
        reviewer_id=user.id,
        reviewer_email=user.email,
        reviewer_role=user.role,
        decision="approved",
        comment=payload.comment,
    )
    plan.status = "approved"
    db.add(approval)
    await record_audit(
        db,
        tenant_id=user.tenant_id,
        actor_id=user.id,
        actor_email=user.email,
        actor_role=user.role,
        action="change_plan.approve",
        resource_type="change_plan",
        resource_id=plan.id,
        details={"comment": payload.comment},
    )
    await db.commit()
    return {"id": plan.id, "status": plan.status, "approved_by": user.email}


@router.post("/plans/{plan_id}/reject")
async def reject_plan(
    plan_id: str,
    payload: DecisionRequest,
    user: User = Depends(require_permission(Permission.CHANGES_APPROVE)),
    db: AsyncSession = Depends(get_db),
) -> dict:
    plan = (
        await db.execute(
            select(ChangePlan).where(ChangePlan.id == plan_id, ChangePlan.tenant_id == user.tenant_id)
        )
    ).scalars().first()
    if not plan:
        raise HTTPException(status_code=404, detail="Change plan not found.")
    if plan.status != "pending":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=f"Plan is '{plan.status}', not 'pending'.")

    approval = Approval(
        tenant_id=user.tenant_id,
        change_plan_id=plan.id,
        reviewer_id=user.id,
        reviewer_email=user.email,
        reviewer_role=user.role,
        decision="rejected",
        comment=payload.comment,
    )
    plan.status = "rejected"
    db.add(approval)
    await record_audit(
        db,
        tenant_id=user.tenant_id,
        actor_id=user.id,
        actor_email=user.email,
        actor_role=user.role,
        action="change_plan.reject",
        resource_type="change_plan",
        resource_id=plan.id,
        details={"comment": payload.comment},
    )
    await db.commit()
    return {"id": plan.id, "status": plan.status, "rejected_by": user.email}


@router.post("/plans/{plan_id}/dry-run")
async def execute_dry_run(
    plan_id: str,
    user: User = Depends(require_permission(Permission.CHANGES_EXECUTE_DRYRUN)),
    db: AsyncSession = Depends(get_db),
) -> dict:
    plan = (
        await db.execute(
            select(ChangePlan).where(ChangePlan.id == plan_id, ChangePlan.tenant_id == user.tenant_id)
        )
    ).scalars().first()
    if not plan:
        raise HTTPException(status_code=404, detail="Change plan not found.")
    if check_and_mark_expired(plan):
        await db.commit()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Cannot execute an expired change plan.")
    if plan.status != "approved":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Refusing execution: plan status is '{plan.status}'. Only approved plans may run dry-run.",
        )

    now = datetime.now(timezone.utc)
    result = {
        "mode": "dry_run_sandbox",
        "live_cloud_modified": False,
        "production_writes_enabled": settings.enable_production_writes,
        "target_resource": plan.target_resource_name,
        "action_type": plan.action_type,
        "simulated_steps": [
            f"Validated authorization for actor {user.email} ({user.role}).",
            f"Verified approved status and unexpired window for plan {plan.id[:8]}.",
            f"Simulated '{plan.action_type}' on '{plan.target_resource_name}' with parameters {plan.proposed_params}.",
            "Post-action verification check (synthetic): PASS — no drift detected.",
        ],
        "executed_at": now.isoformat(),
        "executed_by": user.email,
    }
    plan.status = "dry_run_completed"
    plan.dry_run_result = result
    plan.executed_at = now
    await record_audit(
        db,
        tenant_id=user.tenant_id,
        actor_id=user.id,
        actor_email=user.email,
        actor_role=user.role,
        action="change_plan.dry_run",
        resource_type="change_plan",
        resource_id=plan.id,
        details={"mode": "dry_run_sandbox", "live_cloud_modified": False},
    )
    await db.commit()
    return {"id": plan.id, "status": plan.status, "dry_run_result": result}
