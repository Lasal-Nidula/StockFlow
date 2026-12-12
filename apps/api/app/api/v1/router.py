"""Version 1 API routes."""

from fastapi import APIRouter

from app.api.v1.endpoints import health
from app.modules.auth.router import router as auth_router
from app.modules.auth.tenant_router import router as tenant_router

api_router = APIRouter()
api_router.include_router(health.router, tags=["Health"])
api_router.include_router(auth_router)
api_router.include_router(tenant_router)

__all__ = ["api_router"]
