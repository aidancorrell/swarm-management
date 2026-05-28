"""GitHub App authentication helpers.

Two layers of credentials:

1. **App JWT** (RS256, short-lived ≤ 10 min) — signed with the App's
   private key. Used to identify the App itself, e.g. to list
   installations or to request installation tokens.
2. **Installation access token** (REST-issued, ~1h TTL) — used to act
   on resources for a specific installation. We cache these in
   process so we don't burn rate-limit on every job.

The legacy `github.py` PAT path is kept for self-host single-tenant
flows; new code should call `installation_token(...)` here.
"""

from __future__ import annotations

import asyncio
import time
from dataclasses import dataclass

import httpx
import jwt

GITHUB_API = "https://api.github.com"
APP_JWT_TTL_SECONDS = 9 * 60  # GitHub max is 10 minutes; use 9 to be safe


class GitHubAppError(RuntimeError):
    """Raised when the App-level auth flow fails."""


@dataclass
class CachedToken:
    token: str
    expires_at_unix: float


_token_cache: dict[str, CachedToken] = {}
_cache_lock = asyncio.Lock()


def mint_app_jwt(app_id: str, private_key_pem: str) -> str:
    """Mint a short-lived App JWT (RS256). `iat` is back-dated 60s to
    survive minor clock skew between us and GitHub."""
    if not app_id or not private_key_pem:
        raise GitHubAppError(
            "GITHUB_APP_ID / GITHUB_APP_PRIVATE_KEY not configured"
        )
    now = int(time.time())
    payload = {
        "iat": now - 60,
        "exp": now + APP_JWT_TTL_SECONDS,
        "iss": app_id,
    }
    # PyJWT accepts the PEM string directly; the cryptography backend
    # handles RS256.
    return jwt.encode(payload, private_key_pem, algorithm="RS256")


async def installation_token(
    *,
    installation_id: str,
    app_id: str,
    private_key_pem: str,
    client: httpx.AsyncClient | None = None,
) -> str:
    """Return a valid installation access token, fetching + caching
    a fresh one when the cached entry is expired or absent.

    GitHub installation tokens are valid for ~1h. We refresh at the
    55-minute mark to leave a buffer for long-running jobs that
    started just before expiry.
    """
    now = time.time()
    async with _cache_lock:
        cached = _token_cache.get(installation_id)
        if cached is not None and cached.expires_at_unix - now > 5 * 60:
            return cached.token

    app_jwt = mint_app_jwt(app_id, private_key_pem)
    owns_client = client is None
    client = client or httpx.AsyncClient(timeout=10.0)
    try:
        resp = await client.post(
            f"{GITHUB_API}/app/installations/{installation_id}/access_tokens",
            headers={
                "Authorization": f"Bearer {app_jwt}",
                "Accept": "application/vnd.github+json",
                "X-GitHub-Api-Version": "2022-11-28",
            },
        )
    finally:
        if owns_client:
            await client.aclose()

    if resp.status_code != 201:
        raise GitHubAppError(
            f"GitHub /app/installations/{installation_id}/access_tokens "
            f"returned {resp.status_code}: {resp.text}"
        )

    body = resp.json()
    token: str = body["token"]
    # `expires_at` is ISO-8601 UTC; convert by parsing the seconds-since-now
    # field GitHub doesn't give us directly. Use 55m as a safe lifetime.
    expires_at_unix = now + 55 * 60

    async with _cache_lock:
        _token_cache[installation_id] = CachedToken(
            token=token, expires_at_unix=expires_at_unix
        )
    return token


def clear_token_cache() -> None:
    """Test-only reset of the in-process token cache."""
    _token_cache.clear()


async def list_installations(
    *,
    app_id: str,
    private_key_pem: str,
    client: httpx.AsyncClient | None = None,
) -> list[dict]:
    """Return every installation of this App. Used by the connector UI
    to populate the picker after the user lands back from GitHub."""
    app_jwt = mint_app_jwt(app_id, private_key_pem)
    owns_client = client is None
    client = client or httpx.AsyncClient(timeout=10.0)
    try:
        resp = await client.get(
            f"{GITHUB_API}/app/installations",
            headers={
                "Authorization": f"Bearer {app_jwt}",
                "Accept": "application/vnd.github+json",
                "X-GitHub-Api-Version": "2022-11-28",
            },
        )
    finally:
        if owns_client:
            await client.aclose()
    if resp.status_code != 200:
        raise GitHubAppError(
            f"GitHub /app/installations returned {resp.status_code}: {resp.text}"
        )
    return resp.json()
