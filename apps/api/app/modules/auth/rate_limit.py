"""Database-backed fixed-window rate limiting."""

from datetime import UTC, datetime

from app.core.config import Settings
from app.core.exceptions import TooManyRequestsError
from app.db.session import AsyncSessionFactory
from app.modules.auth.repositories import RateLimitRepository


class RateLimiter:
    """Enforce credential and invitation limits across API instances.

    Counters are committed immediately so a failed authentication attempt still
    consumes its allowance.
    """

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    async def check(
        self,
        bucket: str,
        *,
        limit: int,
        window_seconds: int,
        now: datetime | None = None,
    ) -> None:
        moment = now or datetime.now(UTC)
        epoch = int(moment.timestamp())
        window_start_epoch = epoch - (epoch % window_seconds)
        window_start = datetime.fromtimestamp(window_start_epoch, tz=UTC)

        async with AsyncSessionFactory() as session:
            count = await RateLimitRepository(session).increment(bucket, window_start)
            await session.commit()

        if count > limit:
            retry_after = window_seconds - (epoch - window_start_epoch)
            raise TooManyRequestsError(retry_after=max(retry_after, 1))
