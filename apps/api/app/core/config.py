"""Environment-driven application configuration.

Secrets are never defined in code. Provide values through environment
variables or a local, git-ignored ``.env`` file.
"""

from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from app import __version__

Environment = Literal["development", "test", "staging", "production"]
LogLevel = Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]
RegistrationMode = Literal["self_serve", "invite_only"]
EmailProvider = Literal["console", "ses", "sendgrid", "resend"]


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
    database_migration_url: str | None = None
    db_echo: bool = False
    db_pool_size: int = Field(default=5, ge=1)
    db_max_overflow: int = Field(default=10, ge=0)
    db_pool_pre_ping: bool = True

    cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000"

    request_id_header: str = "X-Request-ID"
    tenant_header: str = "X-Tenant-ID"

    # Reserved for signing non-session secrets (for example webhook payloads).
    # Browser sessions use opaque, hashed tokens and do not depend on this value.
    secret_key: SecretStr | None = None

    # Phase 1 identity configuration.
    app_public_url: str = "http://localhost:3000"
    session_cookie_name: str = "stockflow_session"
    csrf_cookie_name: str = "stockflow_csrf"
    session_idle_minutes: int = Field(default=720, ge=5)
    session_absolute_days: int = Field(default=7, ge=1)
    cookie_secure: bool = False
    argon2_memory_kib: int = Field(default=65536, ge=8192)
    argon2_time_cost: int = Field(default=3, ge=1)
    argon2_parallelism: int = Field(default=1, ge=1)
    password_min_length: int = Field(default=12, ge=8, le=128)
    registration_mode: RegistrationMode = "self_serve"
    email_provider: EmailProvider = "console"
    email_from: str = "no-reply@stockflow.local"

    @model_validator(mode="after")
    def validate_deployment_security(self) -> "Settings":
        """Refuse insecure cookie configuration outside local development."""
        if self.environment in ("staging", "production"):
            if not self.cookie_secure:
                raise ValueError("COOKIE_SECURE must be true outside development.")
            if not self.session_cookie_name.startswith("__Host-"):
                raise ValueError(
                    "SESSION_COOKIE_NAME must use the __Host- prefix outside development."
                )
            if not self.app_public_url.startswith("https://"):
                raise ValueError("APP_PUBLIC_URL must use HTTPS outside development.")
            if self.email_provider == "console":
                raise ValueError("EMAIL_PROVIDER must be a real transport outside development.")
        return self

    @property
    def migration_database_url(self) -> str:
        """Return the owner connection used exclusively by migrations."""
        return self.database_migration_url or self.database_url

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
