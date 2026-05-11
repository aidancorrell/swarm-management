"""Smoke tests for the Anthropic provider construction.

We don't hit the real API here — that lives in integration tests gated on
`ANTHROPIC_API_KEY`. These tests verify the wrapper accepts arguments cleanly
and exposes the streaming interface required by `providers.base.Provider`.
"""

from __future__ import annotations

import pytest
from swarm_core.providers import AnthropicProvider


def test_requires_api_key_or_client() -> None:
    with pytest.raises(ValueError, match="api_key"):
        AnthropicProvider(api_key="")


def test_accepts_api_key() -> None:
    provider = AnthropicProvider(api_key="sk-ant-test")
    assert hasattr(provider, "complete")
