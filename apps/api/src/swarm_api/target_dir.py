"""Guardrails for user-supplied `target_dir` paths.

The web UI and the CLI both let users say "write the scaffolded
project to /Users/aidan/projects/foo". That's a real write to the
host filesystem outside any sandbox, so we need to keep two classes
of mistakes from turning into incidents:

1. **Path traversal / escape.** A caller could pass
   `/etc/passwd` or `~/.ssh` and clobber something important. We
   resolve the path, then check it isn't inside a deny-list of
   sensitive directories.

2. **Multi-tenant misuse.** If the API is exposed to more than one
   user (which today means anyone with `AUTH_SECRET` set), one
   tenant shouldn't be able to write into another's home dir or
   pick a root-owned location. Optional `SWARM_TARGET_DIR_ROOTS`
   env var locks the write surface to a configured allowlist.

Self-host single-user flows that don't set the allowlist still
benefit from the deny-list — `/etc`, `/usr`, `/System`, `/bin`,
`/boot`, `/dev`, `/proc`, `/sys` are always rejected.
"""

from __future__ import annotations

from pathlib import Path

# Absolute paths the validator always refuses regardless of allowlist.
# These are obvious shoot-yourself-in-the-foot targets on *nix.
_SENSITIVE_PREFIXES = (
    "/etc",
    "/usr",
    "/bin",
    "/sbin",
    "/boot",
    "/dev",
    "/proc",
    "/sys",
    "/System",  # macOS
    "/Library",  # macOS — too coarse; safer to refuse
    "/var/db",
    "/var/log",
    "/private/etc",
    "/private/var/db",
)


class TargetDirError(ValueError):
    """Raised when a user-supplied target_dir is unsafe to write to."""


def resolve_target_dir(
    raw: str,
    *,
    allowlist_roots: str = "",
) -> Path:
    """Expand + validate a user-supplied target directory.

    Returns the resolved `Path`. Raises `TargetDirError` if the path is
    relative after expansion, falls under a sensitive prefix, or — when
    `allowlist_roots` is set — isn't inside one of the allowed roots.

    Does NOT create the directory. The caller decides when to
    materialise it; `mkdir(parents=True, exist_ok=True)` happens in
    the orchestrator when the first agent writes a file.
    """
    if not raw or not raw.strip():
        raise TargetDirError("target_dir must be a non-empty path")

    resolved = Path(raw).expanduser().resolve()
    resolved_str = str(resolved)

    if not resolved.is_absolute():
        # `expanduser().resolve()` should always return absolute on a
        # real filesystem, but guard for completeness.
        raise TargetDirError(f"target_dir must resolve to an absolute path: {raw!r}")

    for sensitive in _SENSITIVE_PREFIXES:
        # Exact match or descendant (with a trailing separator so
        # `/etcetera` doesn't get caught by the `/etc` rule).
        if resolved_str == sensitive or resolved_str.startswith(sensitive + "/"):
            raise TargetDirError(
                f"target_dir cannot write to a sensitive location: {sensitive}"
            )

    if allowlist_roots:
        roots = [
            Path(r.strip()).expanduser().resolve()
            for r in allowlist_roots.split(":")
            if r.strip()
        ]
        if roots and not any(_is_within(resolved, root) for root in roots):
            allowed = ", ".join(str(r) for r in roots)
            raise TargetDirError(
                f"target_dir must be inside one of: {allowed}"
            )

    return resolved


def _is_within(child: Path, parent: Path) -> bool:
    """True iff `child` is `parent` or a descendant of it."""
    try:
        child.relative_to(parent)
        return True
    except ValueError:
        return False
