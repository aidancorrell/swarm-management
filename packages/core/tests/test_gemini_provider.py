"""Smoke tests for the Gemini provider — no real API calls.

Verifies construction, lazy-import guard, and message translation logic
without requiring google-genai to be installed.
"""

from __future__ import annotations

import sys
from typing import Any
from unittest.mock import MagicMock, patch

import pytest
from swarm_core.providers.gemini_provider import (
    GeminiChatClient,
    GeminiProvider,
    _anthropic_to_gemini_contents,
)


def _make_fake_genai() -> tuple[MagicMock, MagicMock]:
    """Return (genai, genai_types) mocks that pass the lazy-import guard."""
    genai = MagicMock()
    genai_types = MagicMock()

    def make_content(**kw: Any) -> MagicMock:
        m = MagicMock()
        m.role = kw.get("role", "user")
        m.parts = kw.get("parts", [])
        return m

    def make_part(**kw: Any) -> MagicMock:
        m = MagicMock()
        for k, v in kw.items():
            setattr(m, k, v)
        return m

    genai_types.Content.side_effect = make_content
    genai_types.Part.side_effect = make_part
    genai_types.FunctionCall = MagicMock
    genai_types.FunctionResponse = MagicMock
    return genai, genai_types


def test_gemini_provider_construction() -> None:
    gp = GeminiProvider(api_key="test-key")
    assert hasattr(gp, "complete")


def test_gemini_chat_client_construction() -> None:
    gc = GeminiChatClient(api_key="test-key")
    assert hasattr(gc, "create")


def test_import_guard_raises_without_package() -> None:
    """_import_genai() should raise ImportError when google.genai is absent."""
    from swarm_core.providers.gemini_provider import _import_genai

    with patch.dict(sys.modules, {"google.genai": None, "google.genai.types": None}), pytest.raises(ImportError, match="google-genai"):
        _import_genai()


def test_anthropic_to_gemini_text_message() -> None:
    genai, genai_types = _make_fake_genai()
    with patch("swarm_core.providers.gemini_provider._import_genai", return_value=(genai, genai_types)):
        messages = [{"role": "user", "content": "hello"}]
        result = _anthropic_to_gemini_contents(messages)
    assert len(result) == 1
    assert result[0].role == "user"


def test_anthropic_to_gemini_assistant_role() -> None:
    genai, genai_types = _make_fake_genai()
    with patch("swarm_core.providers.gemini_provider._import_genai", return_value=(genai, genai_types)):
        messages = [{"role": "assistant", "content": "hi there"}]
        result = _anthropic_to_gemini_contents(messages)
    assert result[0].role == "model"


def test_anthropic_to_gemini_tool_use_block() -> None:
    genai, genai_types = _make_fake_genai()
    with patch("swarm_core.providers.gemini_provider._import_genai", return_value=(genai, genai_types)):
        messages = [
            {
                "role": "assistant",
                "content": [
                    {"type": "tool_use", "name": "bash", "input": {"cmd": "ls"}},
                ],
            }
        ]
        result = _anthropic_to_gemini_contents(messages)
    assert len(result) == 1
    assert result[0].role == "model"
    assert len(result[0].parts) == 1


def test_anthropic_to_gemini_tool_result_block() -> None:
    genai, genai_types = _make_fake_genai()
    with patch("swarm_core.providers.gemini_provider._import_genai", return_value=(genai, genai_types)):
        messages = [
            {
                "role": "user",
                "content": [
                    {
                        "type": "tool_result",
                        "tool_use_id": "call_abc",
                        "content": "file.txt",
                    }
                ],
            }
        ]
        result = _anthropic_to_gemini_contents(messages)
    assert len(result) == 1
    assert result[0].role == "user"
