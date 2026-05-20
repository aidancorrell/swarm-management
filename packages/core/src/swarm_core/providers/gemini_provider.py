"""Google Gemini provider — streaming text + tool-use chat client.

Uses the official `google-genai` SDK (package: google-genai>=1.0).
Messages are kept in Anthropic internal format; this module translates.

Tool calling uses Gemini's FunctionDeclaration / FunctionCall / FunctionResponse
protocol. The mapping is:
  Anthropic tool_use  ← Gemini FunctionCall in model response
  Anthropic tool_result ← Gemini FunctionResponse in user turn
"""

from __future__ import annotations

from collections.abc import AsyncIterator, Sequence
from typing import Any

from .base import Message
from .chat import ChatContentBlock, ChatResponse


def _import_genai():
    try:
        import google.genai as genai  # type: ignore[import]
        import google.genai.types as genai_types  # type: ignore[import]
        return genai, genai_types
    except ImportError as e:
        raise ImportError(
            "google-genai package is required for Gemini support. "
            "Install it with: pip install google-genai>=1.0"
        ) from e


class GeminiProvider:
    """Streaming text provider for Google Gemini."""

    def __init__(self, api_key: str):
        self._api_key = api_key

    async def complete(
        self,
        messages: Sequence[Message],
        model: str,
        *,
        system: str | None = None,
        max_tokens: int = 4096,
        temperature: float | None = None,
        **kwargs: object,
    ) -> AsyncIterator[str]:
        genai, genai_types = _import_genai()
        client = genai.Client(api_key=self._api_key)

        contents = []
        if system:
            # Gemini uses system_instruction separately.
            pass
        for m in messages:
            role = m["role"] if isinstance(m, dict) else getattr(m, "role", "user")  # type: ignore[call-overload]
            content = m["content"] if isinstance(m, dict) else getattr(m, "content", "")  # type: ignore[call-overload]
            gemini_role = "model" if role == "assistant" else "user"
            contents.append(genai_types.Content(role=gemini_role, parts=[genai_types.Part(text=str(content))]))

        cfg = genai_types.GenerateContentConfig(max_output_tokens=max_tokens)
        if system:
            cfg.system_instruction = system
        if temperature is not None:
            cfg.temperature = temperature

        stream = await client.aio.models.generate_content_stream(
            model=model, contents=contents, config=cfg
        )
        async for chunk in stream:
            if chunk.text:
                yield chunk.text


class GeminiChatClient:
    """Tool-use chat client for Google Gemini."""

    def __init__(self, api_key: str):
        self._api_key = api_key

    async def create(
        self,
        *,
        model: str,
        system: str,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None,
        temperature: float | None,
        max_tokens: int,
    ) -> ChatResponse:
        genai, genai_types = _import_genai()
        client = genai.Client(api_key=self._api_key)

        contents = _anthropic_to_gemini_contents(messages)

        gemini_tools = None
        if tools:
            fn_decls = []
            for t in tools:
                schema = t.get("input_schema", {})
                fn_decls.append(
                    genai_types.FunctionDeclaration(
                        name=t["name"],
                        description=t.get("description", ""),
                        parameters=schema,
                    )
                )
            gemini_tools = [genai_types.Tool(function_declarations=fn_decls)]

        cfg = genai_types.GenerateContentConfig(
            max_output_tokens=max_tokens,
            system_instruction=system,
        )
        if temperature is not None:
            cfg.temperature = temperature

        resp = await client.aio.models.generate_content(
            model=model,
            contents=contents,
            config=cfg,
            tools=gemini_tools,
        )

        return _gemini_to_chat_response(resp)


def _anthropic_to_gemini_contents(
    messages: list[dict[str, Any]],
) -> list[Any]:
    _genai, genai_types = _import_genai()
    result = []
    for m in messages:
        role = m["role"]
        content = m.get("content")
        gemini_role = "model" if role == "assistant" else "user"

        if isinstance(content, str):
            result.append(
                genai_types.Content(
                    role=gemini_role,
                    parts=[genai_types.Part(text=content)],
                )
            )
        elif isinstance(content, list):
            parts = []
            for block in content:
                btype = block.get("type", "")
                if btype == "text":
                    parts.append(genai_types.Part(text=block.get("text", "")))
                elif btype == "tool_use":
                    parts.append(
                        genai_types.Part(
                            function_call=genai_types.FunctionCall(
                                name=block.get("name", ""),
                                args=block.get("input", {}),
                            )
                        )
                    )
                elif btype == "tool_result":
                    parts.append(
                        genai_types.Part(
                            function_response=genai_types.FunctionResponse(
                                name=block.get("tool_use_id", ""),
                                response={"result": str(block.get("content", ""))},
                            )
                        )
                    )
            if parts:
                result.append(genai_types.Content(role=gemini_role, parts=parts))

    return result


def _gemini_to_chat_response(resp: Any) -> ChatResponse:
    blocks: list[ChatContentBlock] = []

    candidate = resp.candidates[0] if resp.candidates else None
    if candidate is None:
        return ChatResponse(content=[], stop_reason="end_turn")

    finish = getattr(candidate, "finish_reason", None)

    for part in candidate.content.parts or []:
        if hasattr(part, "text") and part.text:
            blocks.append(ChatContentBlock(type="text", text=part.text))
        elif hasattr(part, "function_call") and part.function_call:
            fc = part.function_call
            try:
                inp = dict(fc.args) if fc.args else {}
            except Exception:
                inp = {}
            blocks.append(
                ChatContentBlock(
                    type="tool_use",
                    id=fc.name,
                    name=fc.name,
                    input=inp,
                )
            )

    has_tool_calls = any(b.type == "tool_use" for b in blocks)
    # Gemini finish reasons: STOP, MAX_TOKENS, TOOL_CALLS (older: OTHER)
    stop_reason = "tool_use" if has_tool_calls else "end_turn"
    if finish and str(finish).upper() == "MAX_TOKENS":
        stop_reason = "max_tokens"

    return ChatResponse(content=blocks, stop_reason=stop_reason)
