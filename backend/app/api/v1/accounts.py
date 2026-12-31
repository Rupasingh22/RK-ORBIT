from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_permission
from app.core.permissions import Permission
from app.db.models import CloudAccount, User
from app.db.session import get_db
from app.services.audit import record_audit
from app.services.inventory import sync_cloud_account
from app.services.providers.base import ProviderError
from app.services.providers.registry import get_provider_adapter

router = APIRouter(prefix="/accounts", tags=["Cloud Accounts"])


class CreateAccountRequest(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    provider: str = Field(default="synthetic", pattern="^(synthetic|aws)$")
    external_account_id: str = Field(min_length=4, max_length=120)
    default_region: str = "us-east-1"
    credential_ref: str = Field(default="synthetic://local-demo", max_length=255)


def _serialize_account(a: CloudAccount) -> dict:
    return {
        "id": a.id,
        "name": a.name,
        "provider": a.provider,
        "external_account_id": a.external_account_id,
        "default_region": a.default_region,
        "credential_ref": a.credential_ref,
        "read_only": a.read_only,
        "status": a.status,
        "data_source": a.data_source,
        "last_synced_at": a.last_synced_at.isoformat() if a.last_synced_at else None,
        "last_sync_error": a.last_sync_error,
    }


@router.get("")
async def list_accounts(
    user: User = Depends(require_permission(Permission.ACCOUNTS_READ)),
    db: AsyncSession = Depends(get_db),
) -> list[dict]:
    rows = (
        await db.execute(select(CloudAccount).where(CloudAccount.tenant_id == user.tenant_id))
    ).scalars().all()
    return [_serialize_account(a) for a in rows]


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_account(
    payload: CreateAccountRequest,
    user: User = Depends(require_permission(Permission.ACCOUNTS_WRITE)),
    db: AsyncSession = Depends(get_db),
) -> dict:
    account = CloudAccount(
        tenant_id=user.tenant_id,
        name=payload.name,
        provider=payload.provider,
        external_account_id=payload.external_account_id,
        default_region=payload.default_region,
        credential_ref=payload.credential_ref,
        read_only=True,
        status="pending_verification",
        data_source="synthetic" if payload.provider == "synthetic" else payload.provider,
    )
    db.add(account)
    await db.flush()
    await record_audit(
        db,
        tenant_id=user.tenant_id,
        actor_id=user.id,
        actor_email=user.email,
        actor_role=user.role,
        action="account.create",
        resource_type="cloud_account",
        resource_id=account.id,
        details={"provider": payload.provider, "external_account_id": payload.external_account_id},
    )
    await db.commit()
    return _serialize_account(account)


@router.post("/{account_id}/test")
async def test_account_connection(
    account_id: str,
    user: User = Depends(require_permission(Permission.ACCOUNTS_READ)),
    db: AsyncSession = Depends(get_db),
) -> dict:
    account = (
        await db.execute(
            select(CloudAccount).where(
                CloudAccount.id == account_id,
                CloudAccount.tenant_id == user.tenant_id,
            )
        )
    ).scalars().first()
    if not account:
        raise HTTPException(status_code=404, detail="Cloud account not found.")

    adapter = get_provider_adapter(account.provider)
    try:
        result = await adapter.test_connection(account.credential_ref, account.default_region)
        account.status = "connected" if result.ok else "error"
        account.last_sync_error = None
        await db.commit()
        return {
            "ok": result.ok,
            "provider": result.provider,
            "read_only": result.read_only,
            "message": result.message,
            "data_source": result.data_source,
            "account_alias": result.account_alias,
            "regions": result.regions,
        }
    except ProviderError as exc:
        account.status = "error"
        account.last_sync_error = exc.message
        await db.commit()
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=exc.message)


@router.post("/{account_id}/sync")
async def sync_account(
    account_id: str,
    user: User = Depends(require_permission(Permission.RESOURCES_SYNC)),
    db: AsyncSession = Depends(get_db),
) -> dict:
    account = (
        await db.execute(
            select(CloudAccount).where(
                CloudAccount.id == account_id,
                CloudAccount.tenant_id == user.tenant_id,
            )
        )
    ).scalars().first()
    if not account:
        raise HTTPException(status_code=404, detail="Cloud account not found.")

    try:
        summary = await sync_cloud_account(db, account)
        await record_audit(
            db,
            tenant_id=user.tenant_id,
            actor_id=user.id,
            actor_email=user.email,
            actor_role=user.role,
            action="account.sync",
            resource_type="cloud_account",
            resource_id=account.id,
            details=summary,
        )
        await db.commit()
        return summary
    except ProviderError as exc:
        await db.commit()
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=exc.message)
