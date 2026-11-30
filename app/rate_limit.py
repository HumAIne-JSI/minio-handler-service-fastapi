"""
Rate limiting for specific endpoints only (no change to route signatures).
Applied via middleware; in-memory, per-IP.
"""
import time
import threading
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse

# Limit: 20 POST /auth/auth per 60 seconds per IP
AUTH_RATE_LIMIT = 20
AUTH_WINDOW_SECONDS = 60

_store: dict[str, list[float]] = {}
_lock = threading.Lock()


def _get_client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    if request.client:
        return request.client.host
    return "unknown"


def _prune(timestamps: list[float], window: float) -> list[float]:
    now = time.monotonic()
    return [t for t in timestamps if now - t < window]


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Applies rate limit only to POST /auth/auth. No other endpoints or methods are limited."""

    async def dispatch(self, request: Request, call_next):
        path = request.scope.get("path", "")
        method = request.scope.get("method", "")

        if method != "POST" or not path.endswith("/auth/auth"):
            return await call_next(request)

        ip = _get_client_ip(request)
        now = time.monotonic()

        with _lock:
            if ip not in _store:
                _store[ip] = []
            _store[ip] = _prune(_store[ip], AUTH_WINDOW_SECONDS)
            if len(_store[ip]) >= AUTH_RATE_LIMIT:
                return JSONResponse(
                    status_code=429,
                    content={"detail": "Rate limit exceeded. Please try again later."},
                    headers={"Retry-After": str(AUTH_WINDOW_SECONDS)},
                )
            _store[ip].append(now)

        return await call_next(request)
