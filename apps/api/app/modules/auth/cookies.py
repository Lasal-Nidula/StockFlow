"""Secure cookie helpers for sessions and CSRF tokens."""

from typing import Any

from fastapi import Response

from app.core.config import Settings


def _cookie_options(settings: Settings) -> dict[str, Any]:
    return {
        "path": "/",
        "secure": settings.cookie_secure,
        "samesite": "lax",
    }


def set_session_cookies(
    response: Response,
    settings: Settings,
    *,
    session_token: str,
    csrf_token: str,
) -> None:
    """Issue the session and double-submit CSRF cookies."""
    max_age = settings.session_absolute_days * 24 * 60 * 60
    response.set_cookie(
        key=settings.session_cookie_name,
        value=session_token,
        httponly=True,
        max_age=max_age,
        **_cookie_options(settings),
    )
    response.set_cookie(
        key=settings.csrf_cookie_name,
        value=csrf_token,
        httponly=False,
        max_age=max_age,
        **_cookie_options(settings),
    )


def clear_session_cookies(response: Response, settings: Settings) -> None:
    """Remove session and CSRF cookies."""
    response.delete_cookie(
        key=settings.session_cookie_name,
        httponly=True,
        **_cookie_options(settings),
    )
    response.delete_cookie(
        key=settings.csrf_cookie_name,
        httponly=False,
        **_cookie_options(settings),
    )
