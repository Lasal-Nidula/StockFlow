"""Session and CSRF cookie attribute tests."""

from fastapi import Response

from app.core.config import Settings
from app.modules.auth.cookies import clear_session_cookies, set_session_cookies


def _settings(**overrides: object) -> Settings:
    values: dict[str, object] = {
        "environment": "development",
        "cookie_secure": False,
        "session_cookie_name": "stockflow_session",
        "csrf_cookie_name": "stockflow_csrf",
    }
    values.update(overrides)
    return Settings(**values)  # type: ignore[arg-type]


def _set_cookie_headers(response: Response) -> list[str]:
    return [
        value.decode("latin-1")
        for name, value in response.raw_headers
        if name.lower() == b"set-cookie"
    ]


def test_session_cookie_is_http_only_and_csrf_cookie_is_readable() -> None:
    settings = _settings()
    response = Response()

    set_session_cookies(
        response,
        settings,
        session_token="session-value",
        csrf_token="csrf-value",
    )

    headers = _set_cookie_headers(response)
    session_header = next(header for header in headers if header.startswith("stockflow_session="))
    csrf_header = next(header for header in headers if header.startswith("stockflow_csrf="))

    assert "HttpOnly" in session_header
    assert "SameSite=lax" in session_header
    assert "Path=/" in session_header
    assert "HttpOnly" not in csrf_header


def test_production_cookie_is_secure_and_host_prefixed() -> None:
    settings = _settings(
        environment="production",
        cookie_secure=True,
        session_cookie_name="__Host-stockflow_session",
        app_public_url="https://app.example.com",
        email_provider="resend",
    )
    response = Response()

    set_session_cookies(
        response,
        settings,
        session_token="session-value",
        csrf_token="csrf-value",
    )

    session_header = next(
        header
        for header in _set_cookie_headers(response)
        if header.startswith("__Host-stockflow_session=")
    )

    assert "Secure" in session_header
    assert "Domain" not in session_header


def test_clearing_removes_both_cookies() -> None:
    settings = _settings()
    response = Response()

    clear_session_cookies(response, settings)

    headers = _set_cookie_headers(response)
    assert any(header.startswith('stockflow_session="";') for header in headers)
    assert any(header.startswith('stockflow_csrf="";') for header in headers)
