from fastapi import APIRouter

from app.api.v1 import (
    accounts,
    admin,
    ai,
    approvals,
    auth,
    deployments,
    finops,
    health,
    monitoring,
    resources,
    templates,
)

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(accounts.router)
api_router.include_router(resources.router)
api_router.include_router(monitoring.router)
api_router.include_router(finops.router)
api_router.include_router(deployments.router)
api_router.include_router(templates.router)
api_router.include_router(ai.router)
api_router.include_router(approvals.router)
api_router.include_router(admin.router)
