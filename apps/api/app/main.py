"""StockFlow FastAPI application factory."""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.router import api_router
from app.core.config import get_settings
from app.core.exceptions import register_exception_handlers
from app.core.logging import configure_logging
from app.db.session import dispose_engine
from app.middleware.no_store import NoStoreMiddleware
from app.middleware.request_context import RequestContextMiddleware

logger = logging.getLogger(__name__)


def create_app() -> FastAPI:
    """Build and configure the FastAPI application."""
    settings = get_settings()
    configure_logging(settings.log_level)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        logger.info("application_startup", extra={"environment": settings.environment})
        yield
        await dispose_engine()
        logger.info("application_shutdown")

    application = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description=(
            "Multi-tenant inventory and order management API. "
            "Phase 1 provides identity, tenant membership, and isolation primitives."
        ),
        docs_url=settings.docs_url,
        redoc_url=settings.redoc_url,
        openapi_url=settings.openapi_url,
        lifespan=lifespan,
        openapi_tags=[
            {
                "name": "Health",
                "description": "Process liveness information.",
            },
            {
                "name": "Auth",
                "description": "Registration, sessions, passwords, and invitations.",
            },
            {
                "name": "Tenants",
                "description": "Tenant members, roles, audit, and settings.",
            },
        ],
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=settings.allow_credentials,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=[
            "Authorization",
            "Content-Type",
            "X-CSRF-Token",
            settings.request_id_header,
            settings.tenant_header,
        ],
        expose_headers=[settings.request_id_header, "Retry-After"],
    )
    application.add_middleware(
        RequestContextMiddleware,
        header_name=settings.request_id_header,
    )
    application.add_middleware(
        NoStoreMiddleware,
        path_prefixes=(
            f"{settings.api_v1_prefix}/auth",
            f"{settings.api_v1_prefix}/tenants",
        ),
    )

    register_exception_handlers(application)
    application.include_router(api_router, prefix=settings.api_v1_prefix)

    return application


app = create_app()
