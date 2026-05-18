"""Ollama provider — wraps OpenAI-compatible endpoint at Ollama base URL."""

from __future__ import annotations

from .openai_provider import OpenAIChatClient, OpenAIProvider

OLLAMA_DEFAULT_URL = "http://localhost:11434/v1"


class OllamaProvider(OpenAIProvider):
    def __init__(self, base_url: str = OLLAMA_DEFAULT_URL):
        super().__init__(api_key="ollama", base_url=base_url)


class OllamaChatClient(OpenAIChatClient):
    def __init__(self, base_url: str = OLLAMA_DEFAULT_URL):
        super().__init__(api_key="ollama", base_url=base_url)
