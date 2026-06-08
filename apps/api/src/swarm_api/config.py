"""Runtime configuration loaded from environment variables."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    anthropic_api_key: str = Field(default="", alias="ANTHROPIC_API_KEY")
    openai_api_key: str = Field(default="", alias="OPENAI_API_KEY")
    google_api_key: str = Field(default="", alias="GOOGLE_API_KEY")
    ollama_base_url: str = Field(default="", alias="OLLAMA_BASE_URL")
    database_url: str = Field(
        default="postgresql+psycopg://swarm:swarm@localhost:5432/swarm",
        alias="DATABASE_URL",
    )
    redis_url: str = Field(default="redis://localhost:6379/0", alias="REDIS_URL")
    log_level: str = Field(default="INFO", alias="LOG_LEVEL")
    log_json: bool = Field(default=True, alias="LOG_JSON")
    cors_origins: list[str] = Field(
        default_factory=lambda: ["http://localhost:3000"],
        alias="CORS_ORIGINS",
    )
    agents_dir: Path = Field(
        default=Path(__file__).resolve().parents[4] / "packages" / "agents" / "builtin",
        alias="AGENTS_DIR",
    )
    # Root directory under which each job gets its own workspace folder.
    # `jobs_dir / <job_id>` is created at job start; the background cleanup
    # task prunes finished jobs older than jobs_ttl_hours.
    jobs_dir: Path = Field(
        default=Path("/tmp/swarm-jobs"),
        alias="JOBS_DIR",
    )
    # TTL on job workspace directories. The DB row is retained — only the
    # files on disk are removed. Set to 0 to disable cleanup entirely.
    jobs_ttl_hours: int = Field(default=168, alias="JOBS_TTL_HOURS")  # 7 days
    workspace_cleanup_interval_seconds: int = Field(
        default=3600, alias="WORKSPACE_CLEANUP_INTERVAL_SECONDS"
    )
    # "direct" runs shell commands in the host process (local dev only).
    # "docker" spins up a container per tool call with --network none.
    sandbox_mode: str = Field(default="direct", alias="SANDBOX_MODE")
    sandbox_image: str = Field(default="swarm-sandbox:latest", alias="SANDBOX_IMAGE")
    github_token: str = Field(default="", alias="GITHUB_TOKEN")
    api_key: str = Field(default="", alias="API_KEY")
    registry_url: str = Field(
        default="https://raw.githubusercontent.com/aidancorrell/swarm-agent-registry/main/index.json",
        alias="REGISTRY_URL",
    )
    sentry_dsn: str = Field(default="", alias="SENTRY_DSN")
    sentry_environment: str = Field(default="production", alias="SENTRY_ENVIRONMENT")
    # Reject requests whose declared Content-Length exceeds this byte
    # count. Default 5 MiB — comfortably above any plan JSON we expect,
    # tight enough that a malicious / runaway client can't OOM the API
    # by streaming a huge body. Set to 0 to disable.
    max_request_body_bytes: int = Field(
        default=5 * 1024 * 1024, alias="MAX_REQUEST_BODY_BYTES"
    )
    # Shared HS256 secret used to verify JWTs issued by the Next.js auth
    # layer. When unset, the API runs in single-tenant "solo mode" and
    # every request is treated as the seeded solo user/workspace — the
    # behavior self-hosters have today.
    auth_secret: str = Field(default="", alias="AUTH_SECRET")
    auth_jwt_algorithm: str = Field(default="HS256", alias="AUTH_JWT_ALGORITHM")
    auth_jwt_audience: str = Field(default="swarm-api", alias="AUTH_JWT_AUDIENCE")
    # Fernet key (url-safe base64-encoded 32 bytes) used to encrypt
    # per-workspace secrets at rest. When unset, the /secrets routes
    # return 503 — the backend refuses to store plaintext.
    secrets_master_key: str = Field(default="", alias="SECRETS_MASTER_KEY")
    # Colon-separated list of absolute directory roots that user-supplied
    # `target_dir` values must fall under. Empty (default) means the
    # validator only blocks obvious sensitive paths but otherwise trusts
    # the caller — fine for single-user self-host. Set this to lock the
    # write surface down for multi-tenant deployments. Example:
    #   SWARM_TARGET_DIR_ROOTS=/home/swarm/projects:/srv/swarm
    target_dir_roots: str = Field(default="", alias="SWARM_TARGET_DIR_ROOTS")
    # GitHub App credentials (Phase B1). The numeric ID + private key
    # (PEM, with literal newlines) are needed to mint App JWTs and
    # exchange them for installation access tokens. When unset, the
    # /github/* routes return 503; the legacy PAT-based github.py keeps
    # working for self-host single-tenant flows.
    github_app_id: str = Field(default="", alias="GITHUB_APP_ID")
    github_app_private_key: str = Field(default="", alias="GITHUB_APP_PRIVATE_KEY")
    github_app_name: str = Field(default="", alias="GITHUB_APP_NAME")
    # Used by the webhook receiver to verify X-Hub-Signature-256.
    github_app_webhook_secret: str = Field(
        default="", alias="GITHUB_APP_WEBHOOK_SECRET"
    )
    # Public origin used to build GitHub installation callback URLs.
    public_origin: str = Field(default="http://localhost:8000", alias="PUBLIC_ORIGIN")


@lru_cache
def get_settings() -> Settings:
    return Settings()


# AUTH_SECRET values shipped as dev stubs in other parts of the project
# that must not show up in a real deployment. Strings here trip the
# fail-loud check in `assert_auth_secret_is_real`.
_AUTH_SECRET_PLACEHOLDERS = frozenset(
    {
        # apps/web/auth.ts STUB_AUTH_SECRET.
        "dev-only-stub-secret-do-not-use-in-prod",
        # Common copy-paste-from-docs values.
        "changeme",
        "change-me",
        "replace-me",
        "your-secret-here",
        "secret",
    }
)


def assert_auth_secret_is_real(secret: str) -> None:
    """Refuse to boot in multi-tenant mode with a placeholder secret.

    Solo mode (empty `secret`) is fine — caller skips this check.
    Raises ValueError if the secret is one of the known dev/example
    placeholders. The frontend has the matching P1.2 guard.
    """
    if secret.strip().lower() in _AUTH_SECRET_PLACEHOLDERS:
        raise ValueError(
            "AUTH_SECRET is set to a known placeholder value. Generate a "
            "real one with `openssl rand -base64 48` and set it in the "
            "API process environment (must match the value in the Next.js "
            "process). See ROADMAP §Block 3 / docs/quickstart.md."
        )
