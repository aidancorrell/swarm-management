# Adding a new LLM provider

How to plug a new model provider into swarm. Today the registry ships
adapters for Anthropic, OpenAI, Gemini, and Ollama. Adding a fifth
takes about 30 minutes of code + tests.

## What you're building

Two interfaces, both in `packages/core/src/swarm_core/providers/`:

- **`ChatClient`** (in `chat.py`) — the request/response interface
  the agent runtime calls. One method:
  `async create(messages, model, **kwargs) -> ChatResponse`.
- **`Provider`** (in `base.py`) — the streaming interface for live
  SSE updates to the UI. One method:
  `async complete(messages, model, **kwargs) -> AsyncIterator[str]`.

Almost every provider implements both. The orchestrator uses
`ChatClient` for one-shot calls (architect, planner, reviewer);
the runtime uses `Provider` for token streaming during implementer
runs.

## 1. Add the adapter

Create `packages/core/src/swarm_core/providers/<name>_provider.py`.
Look at `openai_provider.py` for the cleanest template — it covers
both interfaces and has the request/response shape most providers
follow.

```python
# packages/core/src/swarm_core/providers/mistral_provider.py
from collections.abc import AsyncIterator, Sequence
from typing import Any

import httpx

from .base import Provider
from .chat import ChatClient, ChatResponse, Message


class MistralProvider:
    """Streaming + chat adapter for the Mistral API."""

    def __init__(self, api_key: str, *, base_url: str = "https://api.mistral.ai/v1") -> None:
        self._api_key = api_key
        self._base_url = base_url
        self._client = httpx.AsyncClient(timeout=120.0)

    async def complete(
        self,
        messages: Sequence[Message],
        model: str,
        **kwargs: Any,
    ) -> AsyncIterator[str]:
        # Stream from /chat/completions with stream=true. Yield each
        # content delta as it arrives. See openai_provider.py for the
        # SSE-parsing pattern.
        ...

    async def create(
        self,
        messages: Sequence[Message],
        model: str,
        **kwargs: Any,
    ) -> ChatResponse:
        # Non-streaming /chat/completions call. Return a ChatResponse
        # with the full text + token-usage metadata.
        ...
```

## 2. Register it

The `ProviderRegistry` is what dispatches per
`agent.model.provider` in the YAML. Wire your adapter into the
registry the runtime uses — for the API, that's
`apps/api/src/swarm_api/deps.py:get_provider_registry`.

```python
def get_provider_registry() -> ProviderRegistry:
    registry = ProviderRegistry()
    if settings.anthropic_api_key:
        ...
    if settings.mistral_api_key:
        mistral = MistralProvider(api_key=settings.mistral_api_key)
        registry.register("mistral", streaming=mistral, chat=mistral)
    return registry
```

Add `mistral_api_key` to `apps/api/src/swarm_api/config.py`:

```python
mistral_api_key: str = Field(default="", alias="MISTRAL_API_KEY")
```

And the matching env var to `.env.example`.

## 3. Reference it from an agent

Agents say which provider they want via `model.provider`:

```yaml
# packages/agents/community/my-agent/my-agent.yaml
model:
  preferred: mistral-large-latest
  provider: mistral
  temperature: 0.3
```

## 4. Tests

There's a per-provider test file at
`packages/core/tests/test_<name>_provider.py`. Look at
`test_anthropic_provider.py` for the pattern — capture-and-replay
the HTTP layer with `respx` (no network calls in CI).

Minimum coverage:

- One `test_complete_streams_chunks` confirming the streaming parser
  emits tokens in order.
- One `test_create_returns_full_text` confirming the non-streaming
  path returns a complete `ChatResponse`.
- One error-path test — a 429 or a malformed body — confirming the
  runtime's retry layer can grab onto something to retry against.

## 5. Smart-retry integration

The runtime's `_create_with_retry` in
`packages/core/src/swarm_core/runtime/agent_runtime.py` detects rate
limits by:

- HTTP status (429, 5xx)
- SDK exception class names (`RateLimitError`, `APIConnectionError`,
  `APITimeoutError`, etc.)

If your provider uses a typed SDK exception, add its class name to
the `_TRANSIENT_EXCEPTION_NAMES` set in that file. Plain `httpx`
adapters get matched on status code automatically.

## 6. Docs

Add the provider to the table in `README.md` ("Multi-provider") and
to the env var section in `.env.example`. Mention any provider-specific
quirks (e.g. "claude-opus-4-7 rejects `temperature`") in `CLAUDE.md`
so future contributors don't trip on it.

## Checklist

- [ ] `packages/core/src/swarm_core/providers/<name>_provider.py`
- [ ] Wired into `apps/api/src/swarm_api/deps.py:get_provider_registry`
- [ ] Env var added to `config.py` + `.env.example`
- [ ] Three+ tests in `packages/core/tests/test_<name>_provider.py`
- [ ] README + CLAUDE.md notes if there's anything quirky
- [ ] OpenAPI snapshot regenerated only if you exposed a new route
      (most provider PRs won't)
