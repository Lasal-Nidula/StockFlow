"""Version 1 API routes."""

from fastapi import APIRouter

from app.api.v1.endpoints import health
from app.modules.auth.router import router as auth_router
from app.modules.tenants.router import router as tenant_router
from app.modules.products.router import router as products_router
from app.modules.suppliers.router import router as suppliers_router
from app.modules.analytics.router import router as analytics_router
from app.modules.warehouses.router import router as warehouses_router

api_router = APIRouter()
api_router.include_router(health.router, tags=["Health"])
api_router.include_router(auth_router)
api_router.include_router(tenant_router)
api_router.include_router(products_router)
api_router.include_router(warehouses_router)
api_router.include_router(suppliers_router)
api_router.include_router(analytics_router, prefix="/analytics", tags=["Analytics"])

__all__ = ["api_router"]
