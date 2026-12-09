import time
from collections import defaultdict, deque

from fastapi import Request

from app.core.config import settings
from app.core.exceptions import AppError

_hits: dict[str, deque] = defaultdict(deque)


def rate_limit(name: str, limit: int, window_seconds: int):
    """FastAPI dependency: at most `limit` calls per `window_seconds` per client IP."""
    def dep(request: Request) -> None:
        if not settings.rate_limit_enabled:
            return
        key = f"{name}:{request.client.host if request.client else 'unknown'}"
        now = time.monotonic()
        q = _hits[key]
        while q and now - q[0] > window_seconds:
            q.popleft()
        if len(q) >= limit:
            raise AppError(429, "Too many attempts. Please wait a moment and try again.", "rate_limited")
        q.append(now)
    return dep
