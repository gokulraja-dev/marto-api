"""Small in-process sliding-window rate limiter (no extra dependency).

State lives in this process's memory, which is correct for the supported deployment of a single
uvicorn worker. Nginx `limit_req` (docs/DEPLOYMENT.md) is the first line of defence; this is the
second, and protects deployments that run without Nginx.
"""

import time
from collections import defaultdict, deque

from fastapi import HTTPException, Request, status

from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger("rate_limit")

_MAX_KEYS = 10_000


class RateLimiter:
    def __init__(self, name: str, attempts_attr: str, window_attr: str) -> None:
        self.name = name
        self._attempts_attr = attempts_attr
        self._window_attr = window_attr
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    def reset(self) -> None:
        self._hits.clear()

    def __call__(self, request: Request) -> None:
        if not settings.RATE_LIMIT_ENABLED:
            return
        limit = getattr(settings, self._attempts_attr)
        window = getattr(settings, self._window_attr)
        key = request.client.host if request.client else "unknown"
        now = time.monotonic()

        if len(self._hits) > _MAX_KEYS:
            for k in [k for k, q in self._hits.items() if not q or now - q[-1] > window]:
                del self._hits[k]

        hits = self._hits[key]
        while hits and now - hits[0] > window:
            hits.popleft()

        if len(hits) >= limit:
            retry_after = max(1, int(window - (now - hits[0])) + 1)
            logger.warning(
                "rate_limit.exceeded",
                extra={"limiter": self.name, "client_ip": key, "retry_after": retry_after},
            )
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Too many attempts. Please try again later.",
                headers={"Retry-After": str(retry_after)},
            )
        hits.append(now)


login_rate_limit = RateLimiter(
    "login", "LOGIN_RATE_LIMIT_ATTEMPTS", "LOGIN_RATE_LIMIT_WINDOW_SECONDS"
)
register_rate_limit = RateLimiter(
    "register", "REGISTER_RATE_LIMIT_ATTEMPTS", "REGISTER_RATE_LIMIT_WINDOW_SECONDS"
)
