"""In-process token-bucket rate limiter.

Single-instance, in-memory. Suitable for a self-hosted swarm running
one API process; a clustered deployment would want a Redis-backed
limiter (TODO if/when anyone runs it that way).

Used to guard public-facing routes (`/jobs/from-prompt`,
`/github/webhook`) against accidental or hostile abuse:

  - `/jobs/from-prompt` runs the full architect → planner → orchestrator
    chain. Each call burns provider tokens. A loose client can run up a
    bill quickly.
  - `/github/webhook` is reachable from the public internet by anyone
    who can guess the URL (signature verification doesn't fire until
    *after* we've parsed headers and read the body). A malicious storm
    is cheap on the sender side.

Disable for tests by setting `SWARM_RATE_LIMIT_DISABLED=1` or by
calling `.reset()` on the named limiter from a fixture.
"""

from __future__ import annotations

import asyncio
import os
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field

from fastapi import HTTPException, Request, status


@dataclass
class _Bucket:
    tokens: float
    last_refill: float


@dataclass
class RateLimiter:
    """Per-key token-bucket limiter.

    `rate` is tokens-per-second; `burst` is the bucket capacity. A burst
    of 5 over a rate of 10/minute means a client can fire 5 requests
    immediately and then is throttled to 1 every 6 seconds.
    """

    name: str
    rate_per_second: float
    burst: int
    _buckets: dict[str, _Bucket] = field(default_factory=dict)
    _lock: asyncio.Lock = field(default_factory=asyncio.Lock)

    @classmethod
    def per_minute(cls, name: str, *, requests_per_minute: int, burst: int) -> RateLimiter:
        return cls(
            name=name,
            rate_per_second=requests_per_minute / 60.0,
            burst=burst,
        )

    async def try_consume(self, key: str, *, tokens: float = 1.0) -> float:
        """Try to consume `tokens` for `key`.

        Returns 0.0 if allowed; otherwise returns the number of seconds
        the caller must wait before retrying. Callers typically convert
        that to a `Retry-After` header.
        """
        if os.environ.get("SWARM_RATE_LIMIT_DISABLED"):
            return 0.0

        now = time.monotonic()
        async with self._lock:
            bucket = self._buckets.get(key)
            if bucket is None:
                bucket = _Bucket(tokens=float(self.burst), last_refill=now)
                self._buckets[key] = bucket

            elapsed = now - bucket.last_refill
            bucket.tokens = min(
                float(self.burst), bucket.tokens + elapsed * self.rate_per_second
            )
            bucket.last_refill = now

            if bucket.tokens >= tokens:
                bucket.tokens -= tokens
                return 0.0

            # Not enough tokens — compute the wait time until we'd have
            # the deficit refilled.
            deficit = tokens - bucket.tokens
            if self.rate_per_second <= 0:
                return 60.0  # paranoia; shouldn't happen with a sane config
            return deficit / self.rate_per_second

    def reset(self, key: str | None = None) -> None:
        """Clear state. With no key, clears every bucket — useful in
        tests to keep one test's traffic from affecting the next.
        """
        if key is None:
            self._buckets.clear()
        else:
            self._buckets.pop(key, None)


# Named limiters. Module-level so dependency wrappers can close over
# them. Reasonable starting numbers for a self-hosted deployment — tune
# in your own fork if your workload differs.

JOBS_FROM_PROMPT_LIMITER = RateLimiter.per_minute(
    "jobs_from_prompt", requests_per_minute=10, burst=5
)
"""Per-IP cap on /jobs/from-prompt. Each call burns provider tokens, so
this is conservative on purpose."""


WEBHOOK_LIMITER = RateLimiter.per_minute(
    "github_webhook", requests_per_minute=60, burst=20
)
"""Per-IP cap on /github/webhook. Higher because GitHub legitimately
bursts for events like installation_repositories changes."""


def _client_ip(request: Request) -> str:
    """Best-effort client IP for rate-limit keying.

    Honors `X-Forwarded-For` when present (deployments behind a reverse
    proxy / load balancer); falls back to the socket peer. Returns
    `"unknown"` rather than raising — better to throttle on a
    conservative shared key than 500 a real request.
    """
    fwd = request.headers.get("x-forwarded-for")
    if fwd:
        return fwd.split(",")[0].strip()
    if request.client and request.client.host:
        return request.client.host
    return "unknown"


def make_ip_rate_limit_dep(
    limiter: RateLimiter,
) -> Callable[[Request], Awaitable[None]]:
    """Build a FastAPI dependency that throttles by client IP."""

    async def _dep(request: Request) -> None:
        key = _client_ip(request)
        wait = await limiter.try_consume(key)
        if wait > 0:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=f"rate limit exceeded for {limiter.name}; retry in {wait:.1f}s",
                headers={"Retry-After": str(int(wait) + 1)},
            )

    return _dep
