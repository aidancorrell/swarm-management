"""Provider interface.

All providers (Anthropic, OpenAI, Gemini, Ollama, ...) implement the same
streaming `complete` coroutine. Callers consume it as `async for chunk in ...`.
"""

from __future__ import annotations

from collections.abc import AsyncIterator, Sequence
from typing import Protocol, TypedDict


class Message(TypedDict):
    role: str  # "user" | "assistant"
    content: str


class Provider(Protocol):
    """Provider protocol — implement to plug in a new model backend.

    Implementations are async generators: `async def` with `yield` in
    the body. The return type stays `AsyncIterator[str]` (you `async
    for` it directly — no `await` needed before iterating).
    """

    def complete(
        self,
        messages: Sequence[Message],
        model: str,
        *,
        system: str | None = None,
        max_tokens: int = 4096,
        temperature: float | None = None,
        **kwargs: object,
    ) -> AsyncIterator[str]:
        """Stream text chunks from the model.

        Yields incremental text deltas; callers concatenate to get the full
        response. Implementations must not buffer the full response.
        """
        ...
