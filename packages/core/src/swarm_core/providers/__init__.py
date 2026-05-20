"""LLM provider abstractions.

A provider exposes a single async streaming method, `complete`, so that the
rest of the system can stay provider-agnostic. Phase 2 adds OpenAI and Ollama
alongside Anthropic, plus a normalized ChatClient for tool-use.
"""

from .anthropic import AnthropicChatClient, AnthropicProvider
from .base import Message, Provider
from .chat import ChatClient, ChatContentBlock, ChatResponse
from .gemini_provider import GeminiChatClient, GeminiProvider
from .ollama_provider import OllamaChatClient, OllamaProvider
from .openai_provider import OpenAIChatClient, OpenAIProvider
from .registry import ProviderRegistry

__all__ = [
    "AnthropicChatClient",
    "AnthropicProvider",
    "ChatClient",
    "ChatContentBlock",
    "ChatResponse",
    "GeminiChatClient",
    "GeminiProvider",
    "Message",
    "OllamaChatClient",
    "OllamaProvider",
    "OpenAIChatClient",
    "OpenAIProvider",
    "Provider",
    "ProviderRegistry",
]
