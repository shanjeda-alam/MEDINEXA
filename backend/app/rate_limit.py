"""Small in-memory rate limiter.

Counts live in this process, so run ONE backend process (the default). A restart
clears the counters; provider-side spending limits remain the final safety net.
"""

import math
import threading
import time
from collections import deque

from fastapi import HTTPException, Request, status

from app.config import settings

MINUTE = 60
HOUR = 60 * MINUTE
DAY = 24 * HOUR
_MAX_KEYS = 50_000


class RateLimiter:
    def __init__(self) -> None:
        self._hits: dict[str, tuple[int, deque[float]]] = {}
        self._lock = threading.Lock()

    def _live(self, key: str, window: int, now: float) -> deque[float]:
        if key not in self._hits and len(self._hits) >= _MAX_KEYS:
            self._hits = {
                k: (w, q) for k, (w, q) in self._hits.items() if q and q[-1] > now - w
            }
        hits = self._hits.setdefault(key, (window, deque()))[1]
        while hits and hits[0] <= now - window:
            hits.popleft()
        return hits

    def retry_after(self, key: str, limit: int, window: int) -> int:
        """Seconds to wait, or 0 when another request is allowed. Records nothing."""
        now = time.monotonic()
        with self._lock:
            hits = self._live(key, window, now)
            if len(hits) < limit:
                return 0
            oldest = hits[0] if hits else now
            return max(1, math.ceil(oldest + window - now))

    def add(self, key: str, window: int) -> None:
        now = time.monotonic()
        with self._lock:
            self._live(key, window, now).append(now)

    def consume(self, rules: list[tuple[str, int, int]]) -> int:
        """Atomically record one hit on every rule, or none if any rule is full."""
        now = time.monotonic()
        with self._lock:
            live = [(self._live(k, w, now), n, w) for k, n, w in rules]
            for hits, limit, window in live:
                if len(hits) >= limit:
                    oldest = hits[0] if hits else now
                    return max(1, math.ceil(oldest + window - now))
            for hits, _, _ in live:
                hits.append(now)
        return 0

    def clear(self, key: str | None = None) -> None:
        with self._lock:
            if key is None:
                self._hits.clear()
            else:
                self._hits.pop(key, None)


limiter = RateLimiter()


def client_ip(request: Request) -> str:
    """Client address, trusting X-Forwarded-For only for the configured proxies."""
    direct = request.client.host if request.client else "unknown"
    hops = settings.TRUSTED_PROXY_HOPS
    if hops <= 0:
        return direct
    forwarded = [
        part.strip()
        for part in ",".join(request.headers.getlist("x-forwarded-for")).split(",")
        if part.strip()
    ]
    return forwarded[-hops] if len(forwarded) >= hops else direct


def too_many(seconds: int, detail: str = "Too many requests. Please wait and try again.") -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_429_TOO_MANY_REQUESTS,
        detail=detail,
        headers={"Retry-After": str(seconds)},
    )


def enforce(rules: list[tuple[str, int, int]], detail: str | None = None) -> None:
    wait = limiter.consume(rules)
    if wait:
        raise too_many(wait, detail) if detail else too_many(wait)


# --- Password attempts: only failures count, so normal sign-ins are never slowed. ---
def _password_rules(request: Request, email: str) -> list[tuple[str, int, int]]:
    ip = client_ip(request)
    return [
        (f"pw:{ip}:{email}", 5, 15 * MINUTE),
        (f"pw-ip:{ip}", 30, 15 * MINUTE),
        (f"pw-email:{email}", 50, HOUR),
    ]


def check_password_attempts(request: Request, email: str) -> None:
    wait = max(limiter.retry_after(k, n, w) for k, n, w in _password_rules(request, email))
    if wait:
        raise too_many(wait, "Too many failed attempts. Please wait a few minutes and try again.")


def record_password_failure(request: Request, email: str) -> None:
    for key, _, window in _password_rules(request, email):
        limiter.add(key, window)


# --- AI usage: protects both users and the provider bill. ---
def ai_usage_wait(user_id: int, kind: str) -> tuple[int, str]:
    """Reserve one AI call. Returns (seconds to wait, message); 0 means allowed."""
    if kind == "image":
        burst, per_user, total = 3, settings.AI_IMAGE_DAILY_PER_USER, settings.AI_IMAGE_DAILY_TOTAL
    else:
        burst, per_user, total = 10, settings.AI_CHAT_DAILY_PER_USER, settings.AI_CHAT_DAILY_TOTAL
    wait = limiter.consume([
        (f"ai:{kind}:min:{user_id}", burst, MINUTE),
        (f"ai:{kind}:day:{user_id}", per_user, DAY),
        (f"ai:{kind}:total", total, DAY),
    ])
    if not wait:
        return 0, ""
    if wait <= MINUTE:
        return wait, "You are sending messages quickly. Please wait a minute and try again."
    return wait, (
        "The daily limit for the AI assistant has been reached. Please try again later. "
        "If this is urgent, call 999 or go to the nearest hospital."
    )
