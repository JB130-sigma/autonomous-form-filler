"""
app/middleware/rate_limit.py
----------------------------
Sliding-window per-client IP rate limiting middleware for API endpoints.
Configurable via RATE_LIMIT_RPM (requests per minute).
Disabled automatically when ENV='test' unless header `X-Enforce-RateLimit: 1`
or env `ENFORCE_RATE_LIMIT=true` is set, so rapid unit tests remain deterministic.
"""

from __future__ import annotations

import os
import threading
import time
from collections import deque
from typing import Deque

from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request


class RateLimitMiddleware(BaseHTTPMiddleware):
    def __init__(self, app, max_requests_per_minute: int | None = None):
        super().__init__(app)
        self.default_rpm = max_requests_per_minute or int(os.getenv("RATE_LIMIT_RPM", "120"))
        self._lock = threading.Lock()
        self._buckets: dict[str, Deque[float]] = {}
        self._last_prune: float = time.monotonic()

    async def dispatch(self, request: Request, call_next):
        if request.url.path == "/health":
            return await call_next(request)

        env = os.getenv("ENV", "dev").lower()
        enforce_test = os.getenv("ENFORCE_RATE_LIMIT", "").lower() in ("1", "true") or request.headers.get("X-Enforce-RateLimit") == "1"
        if env == "test" and not enforce_test:
            return await call_next(request)

        raw_limit = os.getenv("RATE_LIMIT_RPM") or str(self.default_rpm)
        # Only honor per-request override header during automated tests
        if env == "test":
            raw_limit = request.headers.get("X-RateLimit-Override") or raw_limit
        try:
            limit = max(1, int(raw_limit))
        except (TypeError, ValueError):
            limit = self.default_rpm

        client_ip = request.client.host if request.client else "unknown"
        now = time.monotonic()
        window_start = now - 60.0

        with self._lock:
            # Periodically prune stale IP buckets to avoid unbounded memory growth
            if now - self._last_prune > 300.0:
                stale_ips = [ip for ip, q in self._buckets.items() if not q or q[-1] < window_start]
                for ip in stale_ips:
                    self._buckets.pop(ip, None)
                self._last_prune = now

            dq = self._buckets.setdefault(client_ip, deque())
            while dq and dq[0] < window_start:
                dq.popleft()
            if len(dq) >= limit:
                return JSONResponse(
                    status_code=429,
                    content={"detail": "Rate limit exceeded. Please retry after 60 seconds."},
                    headers={"Retry-After": "60"},
                )
            dq.append(now)

        return await call_next(request)
