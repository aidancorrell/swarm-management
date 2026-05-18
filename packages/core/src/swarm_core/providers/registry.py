"""Provider registry — maps provider names to streaming + chat clients."""

from __future__ import annotations

from .base import Provider
from .chat import ChatClient


class ProviderRegistry:
    def __init__(self) -> None:
        self._streaming: dict[str, Provider] = {}
        self._chat: dict[str, ChatClient] = {}

    def register(self, name: str, *, streaming: Provider, chat: ChatClient) -> None:
        self._streaming[name] = streaming
        self._chat[name] = chat

    def register_chat(self, name: str, client: ChatClient) -> None:
        """Register a chat-only provider (no streaming)."""
        self._chat[name] = client

    def get_streaming(self, provider: str) -> Provider:
        client = self._streaming.get(provider) or self._streaming.get("anthropic")
        if client is None:
            raise ValueError(
                f"No streaming provider registered: {provider!r}. "
                f"Available: {list(self._streaming)}"
            )
        return client

    def get_chat(self, provider: str) -> ChatClient:
        client = self._chat.get(provider) or self._chat.get("anthropic")
        if client is None:
            raise ValueError(
                f"No chat provider registered: {provider!r}. "
                f"Available: {list(self._chat)}"
            )
        return client

    def has_provider(self, name: str) -> bool:
        return name in self._streaming or name in self._chat
