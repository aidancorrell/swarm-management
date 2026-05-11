"""LLM provider abstractions.

A provider exposes a single async streaming method, `complete`, so that the
rest of the system can stay provider-agnostic. Phase 0 ships Anthropic only;
OpenAI, Google, and Ollama land in Phase 2.
"""

from .anthropic import AnthropicProvider
from .base import Message, Provider

__all__ = ["AnthropicProvider", "Message", "Provider"]
