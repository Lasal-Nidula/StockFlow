"""Liveness endpoint."""

from typing import Annotated

from fastapi import APIRouter, Depends

from app.core.config import Settings, get_settings
from app.schemas.common import HealthResponse
from app.services.health import HealthService

router = APIRouter()


@router.get(
    "/health",
    response_model=HealthResponse,
    summary="Service health check",
    description="Return liveness information for the StockFlow API.",
)
async def read_health(
    settings: Annotated[Settings, Depends(get_settings)],
) -> HealthResponse:
    return HealthService(settings).get_health()
