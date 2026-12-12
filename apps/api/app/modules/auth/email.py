"""Email delivery abstraction.

Phase 1 ships a console transport for local development. Production providers
are selected by configuration but must be implemented before deployment.
"""

import logging
from dataclasses import dataclass
from typing import Protocol

from app.core.config import Settings

logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class EmailMessage:
    """A transactional email independent of any provider SDK."""

    to: str
    subject: str
    body: str


class EmailSender(Protocol):
    """Port for transactional email delivery."""

    async def send(self, message: EmailMessage) -> None: ...


class ConsoleEmailSender:
    """Development transport that records messages instead of sending them."""

    def __init__(self) -> None:
        self.outbox: list[EmailMessage] = []

    async def send(self, message: EmailMessage) -> None:
        self.outbox.append(message)
        logger.info("email_queued", extra={"recipient": message.to, "subject": message.subject})
        logger.debug("email_body", extra={"body": message.body})


def build_email_sender(settings: Settings) -> EmailSender:
    """Create the configured transport, failing fast for unimplemented ones."""
    if settings.email_provider == "console":
        return ConsoleEmailSender()
    raise RuntimeError(
        f"Email provider '{settings.email_provider}' is not implemented yet. "
        "Configure EMAIL_PROVIDER=console for local development."
    )


def verification_message(settings: Settings, *, recipient: str, token: str) -> EmailMessage:
    link = f"{settings.app_public_url.rstrip('/')}/verify-email?token={token}"
    return EmailMessage(
        to=recipient,
        subject="Verify your StockFlow email address",
        body=f"Confirm your email address by opening this link:\n\n{link}\n",
    )


def password_reset_message(settings: Settings, *, recipient: str, token: str) -> EmailMessage:
    link = f"{settings.app_public_url.rstrip('/')}/reset-password?token={token}"
    return EmailMessage(
        to=recipient,
        subject="Reset your StockFlow password",
        body=(
            "Use the link below to choose a new password. "
            "If you did not request this, you can ignore the message.\n\n"
            f"{link}\n"
        ),
    )


def invitation_message(
    settings: Settings,
    *,
    recipient: str,
    tenant_name: str,
    role: str,
    token: str,
) -> EmailMessage:
    link = f"{settings.app_public_url.rstrip('/')}/invitations/accept?token={token}"
    return EmailMessage(
        to=recipient,
        subject=f"You have been invited to {tenant_name} on StockFlow",
        body=(
            f"You have been invited to join {tenant_name} as {role}.\n\n"
            f"Accept the invitation here:\n\n{link}\n"
        ),
    )
