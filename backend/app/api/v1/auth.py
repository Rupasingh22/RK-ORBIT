from datetime import datetime, timezone
import jwt
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.config import settings
from app.core.permissions import RoleName, list_permissions_for_role
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    hash_token,
    verify_password,
)
from app.db.models import RefreshToken, Tenant, User
from app.db.session import get_db
from app.services.audit import record_audit

router = APIRouter(prefix="/auth", tags=["Authentication"])


class RegisterRequest(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=120)
    password: str = Field(min_length=8, max_length=128)
    tenant_name: str | None = None
    role: RoleName = RoleName.CLOUD_ENGINEER


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class RefreshRequest(BaseModel):
    refresh_token: str


def _serialize_user(user: User) -> dict:
    return {
        "id": user.id,
        "tenant_id": user.tenant_id,
        "email": user.email,
        "full_name": user.full_name,
        "role": user.role,
        "permissions": list_permissions_for_role(user.role),
        "is_active": user.is_active,
        "last_login_at": user.last_login_at.isoformat() if user.last_login_at else None,
    }


@router.post("/register", status_code=status.HTTP_201_CREATED)
async def register(payload: RegisterRequest, db: AsyncSession = Depends(get_db)) -> dict:
    existing = (await db.execute(select(User).where(User.email == payload.email.lower()))).scalars().first()
    if existing:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="An account with this email already exists.")

    tenant_label = (payload.tenant_name or settings.demo_tenant_name).strip()
    slug = tenant_label.lower().replace(" ", "-")
    tenant = (await db.execute(select(Tenant).where(Tenant.slug == slug))).scalars().first()
    if not tenant:
        tenant = Tenant(name=tenant_label, slug=slug)
        db.add(tenant)
        await db.flush()

    user = User(
        tenant_id=tenant.id,
        email=payload.email.lower(),
        full_name=payload.full_name.strip(),
        password_hash=hash_password(payload.password),
        role=payload.role.value,
        is_active=True,
    )
    db.add(user)
    await db.flush()

    access_token = create_access_token(user.id, user.tenant_id, user.role, user.email)
    refresh_token, refresh_exp = create_refresh_token(user.id, user.tenant_id)
    db.add(
        RefreshToken(
            user_id=user.id,
            tenant_id=user.tenant_id,
            token_hash=hash_token(refresh_token),
            expires_at=refresh_exp,
        )
    )
    await record_audit(
        db,
        tenant_id=user.tenant_id,
        actor_id=user.id,
        actor_email=user.email,
        actor_role=user.role,
        action="auth.register",
        resource_type="user",
        resource_id=user.id,
    )
    await db.commit()
    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "bearer",
        "user": _serialize_user(user),
    }


@router.post("/login")
async def login(payload: LoginRequest, db: AsyncSession = Depends(get_db)) -> dict:
    user = (await db.execute(select(User).where(User.email == payload.email.lower()))).scalars().first()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password.")
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="User account is disabled.")

    user.last_login_at = datetime.now(timezone.utc)
    access_token = create_access_token(user.id, user.tenant_id, user.role, user.email)
    refresh_token, refresh_exp = create_refresh_token(user.id, user.tenant_id)
    db.add(
        RefreshToken(
            user_id=user.id,
            tenant_id=user.tenant_id,
            token_hash=hash_token(refresh_token),
            expires_at=refresh_exp,
        )
    )
    await record_audit(
        db,
        tenant_id=user.tenant_id,
        actor_id=user.id,
        actor_email=user.email,
        actor_role=user.role,
        action="auth.login",
        resource_type="user",
        resource_id=user.id,
    )
    await db.commit()
    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "bearer",
        "user": _serialize_user(user),
    }


@router.post("/refresh")
async def refresh_tokens(payload: RefreshRequest, db: AsyncSession = Depends(get_db)) -> dict:
    try:
        decoded = decode_token(payload.refresh_token, expected_type="refresh")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired refresh token.")

    t_hash = hash_token(payload.refresh_token)
    stored = (
        await db.execute(
            select(RefreshToken).where(
                RefreshToken.token_hash == t_hash,
                RefreshToken.revoked_at.is_(None),
            )
        )
    ).scalars().first()
    if not stored:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Refresh token revoked or unknown.")

    user = (
        await db.execute(select(User).where(User.id == decoded["sub"], User.is_active.is_(True)))
    ).scalars().first()
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found.")

    stored.revoked_at = datetime.now(timezone.utc)
    access_token = create_access_token(user.id, user.tenant_id, user.role, user.email)
    new_refresh, new_exp = create_refresh_token(user.id, user.tenant_id)
    db.add(
        RefreshToken(
            user_id=user.id,
            tenant_id=user.tenant_id,
            token_hash=hash_token(new_refresh),
            expires_at=new_exp,
        )
    )
    await db.commit()
    return {
        "access_token": access_token,
        "refresh_token": new_refresh,
        "token_type": "bearer",
        "user": _serialize_user(user),
    }


@router.post("/logout")
async def logout(payload: RefreshRequest, db: AsyncSession = Depends(get_db)) -> dict:
    t_hash = hash_token(payload.refresh_token)
    stored = (
        await db.execute(select(RefreshToken).where(RefreshToken.token_hash == t_hash))
    ).scalars().first()
    if stored and stored.revoked_at is None:
        stored.revoked_at = datetime.now(timezone.utc)
        await db.commit()
    return {"status": "logged_out"}


@router.get("/me")
async def get_me(user: User = Depends(get_current_user)) -> dict:
    return _serialize_user(user)
