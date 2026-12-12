"""Request-scoped context values shared by middleware and logging."""

from contextvars import ContextVar

request_id_context: ContextVar[str | None] = ContextVar("request_id", default=None)


def get_request_id() -> str | None:
    """Return the request identifier for the current execution context."""
    return request_id_context.get()
