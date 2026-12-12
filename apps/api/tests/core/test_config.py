"""Unit tests for configuration parsing."""

from app.core.config import Settings


def test_cors_origins_are_normalized() -> None:
    settings = Settings(cors_origins=" https://one.example , https://two.example ")

    assert settings.cors_origins_list == ["https://one.example", "https://two.example"]
    assert settings.allow_credentials is True


def test_wildcard_origin_disables_credentials() -> None:
    settings = Settings(cors_origins="*")

    assert settings.allow_credentials is False
