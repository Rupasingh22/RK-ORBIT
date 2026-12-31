from datetime import datetime, timezone
from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.db.session import get_db
from app.services.monitoring import get_worker_status

router = APIRouter(tags=["Health"])


@router.get("/health")
async def health_check() -> dict:
    return {
        "status": "ok",
        "service": settings.app_name,
        "environment": settings.app_env,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "default_provider": settings.default_cloud_provider,
        "live_aws_enabled": settings.enable_live_aws,
        "production_writes_enabled": settings.enable_production_writes,
        "ai_mode": settings.ai_provider_mode,
    }


@router.get("/health/ready")
async def readiness_check(db: AsyncSession = Depends(get_db)) -> dict:
    db_ok = False
    db_error = None
    try:
        await db.execute(text("SELECT 1"))
        db_ok = True
    except Exception as exc:
        db_error = str(exc)

    return {
        "status": "ready" if db_ok else "degraded",
        "database": {
            "ok": db_ok,
            "dialect": "postgresql" if settings.is_postgres else "sqlite",
            "error": db_error,
        },
        "redis": {"enabled": settings.redis_enabled},
        "metric_worker": get_worker_status(),
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
