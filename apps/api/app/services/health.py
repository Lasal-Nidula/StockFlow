"""Application health service."""

from app.core.config import Settings
from app.schemas.common import HealthResponse


class HealthService:
    """Build liveness information without touching external dependencies."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    def get_health(self) -> HealthResponse:
        return HealthResponse(
            service=self._settings.app_name,
            version=self._settings.app_version,
            environment=self._settings.environment,
        )
