"""Backend P1.3 — fail-loud when AUTH_SECRET is a known placeholder.

Pairs with the frontend P1.2 guard in `apps/web/auth.ts`. Solo mode
(empty AUTH_SECRET) is unaffected.
"""

from __future__ import annotations

import pytest
from swarm_api.config import assert_auth_secret_is_real


def test_real_looking_secret_passes() -> None:
    # 48 url-safe chars, what `openssl rand -base64 48` produces.
    assert_auth_secret_is_real("jK9q3nF8wQzL6dA4Vp7bR1eMcXyT2sH5oN0gIuY8a")


def test_frontend_dev_stub_is_rejected() -> None:
    with pytest.raises(ValueError, match="placeholder"):
        assert_auth_secret_is_real("dev-only-stub-secret-do-not-use-in-prod")


@pytest.mark.parametrize(
    "placeholder",
    ["changeme", "change-me", "replace-me", "your-secret-here", "secret"],
)
def test_common_copy_paste_values_rejected(placeholder: str) -> None:
    with pytest.raises(ValueError, match="placeholder"):
        assert_auth_secret_is_real(placeholder)


def test_case_and_whitespace_tolerance() -> None:
    # "CHANGEME" with surrounding whitespace should still trip.
    with pytest.raises(ValueError, match="placeholder"):
        assert_auth_secret_is_real("  CHANGEME  ")


def test_short_but_non_placeholder_secret_passes() -> None:
    # Length isn't the test here — we trust the operator on entropy as
    # long as they didn't copy a literal placeholder. (Frontend P1.2
    # uses the same strategy.)
    assert_auth_secret_is_real("abc123")
