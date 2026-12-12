"""Environment-driven application configuration.

Secrets are never defined in code. Provide values through environment
variables or a local, git-ignored ``.env`` file.
"""

from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

from app import __version__

Environment = Literal["development", "test", "staging", "production"]
LogLevel = Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]


class Settings(BaseSettings):
    """Runtime settings loaded from the environment."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_name: str = "StockFlow API"
    app_version: str = __version__
    environment: Environment = "development"
    debug: bool = False
    log_level: LogLevel = "INFO"

    api_v1_prefix: str = "/api/v1"
    documents_enabled: bool = True

    database_url: str = "postgresql+asyncpg://localhost:5432/stockflow"
    db_echo: bool = False
    db_pool_size: int = Field(default=5, ge=1)
    db_max_overflow: int = Field(default=10, ge=0)
    db_pool_pre_ping: bool = True

    cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000"

    request_id_header: str = "X-Request-ID"
    tenant_header: str = "X-Tenant-ID"

    # Authentication is not implemented in this phase. The setting exists so
    # future features can fail fast when a secret is missing in production.
    secret_key: SecretStr | None = None

    @property
    def cors_origins_list(self) -> list[str]:
        """Return CORS origins as a normalized list."""
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def allow_credentials(self) -> bool:
        """Wildcard origins cannot be combined with credentialed requests."""
        return "*" not in self.cors_origins_list

    @property
    def docs_url(self) -> str | None:
        """Expose interactive API docs only when explicitly enabled."""
        return "/docs" if self.documents_enabled else None

    @property
    def redoc_url(self) -> str | None:
        """Expose ReDoc only when explicitly enabled."""
        return "/redoc" if self.documents_enabled else None

    @property
    def openapi_url(self) -> str | None:
        """Expose the OpenAPI schema only when explicitly enabled."""
        return f"{self.api_v1_prefix}/openapi.json" if self.documents_enabled else None


@lru_cache
def get_settings() -> Settings:
    """Return a process-wide cached settings instance."""
    return Settings()
