"""Cache-control middleware for identity and tenancy responses."""

from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import Response
from starlette.types import ASGIApp


class NoStoreMiddleware(BaseHTTPMiddleware):
    """Mark sensitive API prefixes as non-cacheable.

    This runs outside exception handling so handled error responses, including
    authentication failures, also carry the header.
    """

    def __init__(self, app: ASGIApp, path_prefixes: tuple[str, ...]) -> None:
        super().__init__(app)
        self._path_prefixes = path_prefixes

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        response = await call_next(request)
        if request.url.path.startswith(self._path_prefixes):
            response.headers["Cache-Control"] = "no-store"
        return response
