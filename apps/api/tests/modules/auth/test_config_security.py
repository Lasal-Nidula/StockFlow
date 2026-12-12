"""Deployment security configuration tests."""

import pytest
from pydantic import ValidationError

from app.core.config import Settings


def test_development_allows_local_cookie_configuration() -> None:
    settings = Settings(
        environment="development",
        cookie_secure=False,
        session_cookie_name="stockflow_session",
    )

    assert settings.migration_database_url == settings.database_url


def test_production_requires_secure_host_cookie() -> None:
    with pytest.raises(ValidationError):
        Settings(
            environment="production",
            cookie_secure=False,
            session_cookie_name="stockflow_session",
        )


def test_production_requires_https_public_url() -> None:
    with pytest.raises(ValidationError):
        Settings(
            environment="production",
            cookie_secure=True,
            session_cookie_name="__Host-stockflow_session",
            app_public_url="http://app.example.com",
        )


def test_production_accepts_hardened_configuration() -> None:
    settings = Settings(
        environment="production",
        cookie_secure=True,
        session_cookie_name="__Host-stockflow_session",
        app_public_url="https://app.example.com",
        email_provider="resend",
    )

    assert settings.session_cookie_name.startswith("__Host-")


def test_production_rejects_console_email_transport() -> None:
    with pytest.raises(ValidationError):
        Settings(
            environment="production",
            cookie_secure=True,
            session_cookie_name="__Host-stockflow_session",
            app_public_url="https://app.example.com",
            email_provider="console",
        )


def test_migration_url_prefers_explicit_owner_connection() -> None:
    settings = Settings(
        database_url="postgresql+asyncpg://app@db/stockflow",
        database_migration_url="postgresql+asyncpg://owner@db/stockflow",
    )

    assert settings.migration_database_url.endswith("owner@db/stockflow")
