"""Per-workspace encrypted secrets.

Secrets are stored as Fernet ciphertext keyed by `(workspace_id, name)`.
The master key lives only in `SECRETS_MASTER_KEY` and never touches the
DB. We deliberately keep the plaintext API surface small — only writes
take values; reads return the list of names, not the values, so a
compromised JWT can't exfiltrate keys via the HTTP API.

Service-internal callers (orchestrator, github.py) use `decrypt_for_use`
to materialize a secret in-process when they need to call out to a
provider.
"""

from __future__ import annotations

import secrets as stdlib_secrets
from datetime import UTC, datetime

from cryptography.fernet import Fernet, InvalidToken
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker

from .db import SecretRecord


class SecretsError(RuntimeError):
    """Raised when secrets are unavailable (e.g. master key not configured)."""


def _fernet(master_key: str) -> Fernet:
    if not master_key:
        raise SecretsError(
            "SECRETS_MASTER_KEY not configured; refusing to store plaintext"
        )
    try:
        return Fernet(master_key.encode())
    except ValueError as exc:
        raise SecretsError(f"SECRETS_MASTER_KEY is not a valid Fernet key: {exc}") from exc


def generate_master_key() -> str:
    """Convenience for self-hosters: `python -m swarm_api.secrets_store`-style."""
    return Fernet.generate_key().decode()


async def put_secret(
    session_factory: async_sessionmaker,
    *,
    workspace_id: str,
    name: str,
    value: str,
    master_key: str,
) -> None:
    """Upsert a secret. Always re-encrypts with a fresh nonce."""
    cipher = _fernet(master_key)
    ciphertext = cipher.encrypt(value.encode())
    now = datetime.now(UTC)
    async with session_factory() as session:
        existing = await session.execute(
            select(SecretRecord).where(
                SecretRecord.workspace_id == workspace_id,
                SecretRecord.name == name,
            )
        )
        record = existing.scalars().first()
        if record is None:
            session.add(
                SecretRecord(
                    id=stdlib_secrets.token_hex(12),
                    workspace_id=workspace_id,
                    name=name,
                    ciphertext=ciphertext,
                    created_at=now,
                    updated_at=now,
                )
            )
        else:
            record.ciphertext = ciphertext
            record.updated_at = now
        await session.commit()


async def list_secret_names(
    session_factory: async_sessionmaker,
    *,
    workspace_id: str,
) -> list[str]:
    async with session_factory() as session:
        result = await session.execute(
            select(SecretRecord.name)
            .where(SecretRecord.workspace_id == workspace_id)
            .order_by(SecretRecord.name)
        )
        return [row[0] for row in result.all()]


async def delete_secret(
    session_factory: async_sessionmaker,
    *,
    workspace_id: str,
    name: str,
) -> bool:
    async with session_factory() as session:
        result = await session.execute(
            select(SecretRecord).where(
                SecretRecord.workspace_id == workspace_id,
                SecretRecord.name == name,
            )
        )
        record = result.scalars().first()
        if record is None:
            return False
        await session.delete(record)
        await session.commit()
        return True


async def decrypt_for_use(
    session_factory: async_sessionmaker,
    *,
    workspace_id: str,
    name: str,
    master_key: str,
) -> str | None:
    """Service-internal lookup: returns the plaintext value or None.

    Not exposed over HTTP. Used by orchestrator/runtime to inject the
    right provider key into agent runs.
    """
    cipher = _fernet(master_key)
    async with session_factory() as session:
        result = await session.execute(
            select(SecretRecord.ciphertext).where(
                SecretRecord.workspace_id == workspace_id,
                SecretRecord.name == name,
            )
        )
        row = result.first()
        if row is None:
            return None
    try:
        return cipher.decrypt(row[0]).decode()
    except InvalidToken as exc:
        raise SecretsError(
            f"failed to decrypt secret {name!r}: master key may have rotated"
        ) from exc
