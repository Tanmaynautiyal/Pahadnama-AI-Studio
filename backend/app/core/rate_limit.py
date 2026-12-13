"""In-memory sliding-window rate limiter for auth endpoints.

Suitable for a single-process deployment; swap the storage backend for Redis
when running multiple workers. Deliberately external to the auth service so
the limiter can be reused (and tested) independently.
"""
import threading
import time
from collections import defaultdict, deque

from fastapi import Request

from app.core.config import settings
from app.core.exceptions import RateLimitError


class SlidingWindowLimiter:
    """Limits each client key to `max_attempts` events per `window_seconds`."""

    def __init__(self, max_attempts: int, window_seconds: float) -> None:
        self.max_attempts = max_attempts
        self.window_seconds = window_seconds
        self._attempts: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def check(self, key: str) -> None:
        """Record an attempt for `key`; raise 429 when over the limit."""
        now = time.monotonic()
        with self._lock:
            attempts = self._attempts[key]
            cutoff = now - self.window_seconds
            while attempts and attempts[0] < cutoff:
                attempts.popleft()
            if len(attempts) >= self.max_attempts:
                raise RateLimitError("Too many attempts — try again later")
            attempts.append(now)

    def reset(self) -> None:
        """Clear all state (used by tests)."""
        with self._lock:
            self._attempts.clear()


auth_limiter = SlidingWindowLimiter(
    max_attempts=settings.AUTH_RATE_LIMIT_ATTEMPTS,
    window_seconds=settings.AUTH_RATE_LIMIT_WINDOW_SECONDS,
)


def client_key(request: Request) -> str:
    """Best-effort client identity for rate limiting."""
    if request.client:
        return f"ip:{request.client.host}"
    return "ip:unknown"


def rate_limit_auth(request: Request) -> None:
    """FastAPI dependency: throttle register/login/refresh per client IP."""
    auth_limiter.check(client_key(request))
