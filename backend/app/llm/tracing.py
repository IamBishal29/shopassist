"""Tracing for LLM calls: a decorator around any `LLMClient`.

`TracingLLMClient` has the same shape as the client it wraps (like a Scrutor `Decorate<>`
in .NET), so services never know tracing exists. Each chat/stream/embed call becomes one
Langfuse "generation" with model, latency, tokens and errors. Calls made during the same
HTTP request share one trace, keyed by our request id (the same id as in the JSON logs).

Privacy: only `redact()`-ed, truncated text leaves the process; tool arguments and
embedding inputs are never sent. Tracing never breaks a call: tracer errors are logged.
"""

import logging
from collections.abc import AsyncIterator, Sequence
from typing import Any, Protocol

from langfuse import Langfuse
from langfuse.types import TraceContext

from app.core.config import Settings
from app.core.logging import redact, request_id_var
from app.llm.base import ChatMessage, ChatResponse, LLMClient, ToolSpec, Usage

logger = logging.getLogger(__name__)

PREVIEW_CHARS = 200  # enough to debug a prompt in the UI, too little to copy a conversation


class Observation(Protocol):
    def finish(self, *, output: Any, usage: Usage | None, error: str | None) -> None: ...


class Tracer(Protocol):
    def start(
        self, name: str, *, model: str, input: Any, metadata: dict[str, Any]
    ) -> Observation: ...

    def flush(self) -> None: ...


class TracingLLMClient:
    """LLMClient decorator that records every call with a `Tracer`."""

    def __init__(
        self, inner: LLMClient, tracer: Tracer, *, chat_model: str, embedding_model: str
    ) -> None:
        self._inner = inner
        self._tracer = tracer
        self._chat_model = chat_model
        self._embedding_model = embedding_model

    async def chat(
        self, messages: Sequence[ChatMessage], tools: Sequence[ToolSpec] = ()
    ) -> ChatResponse:
        obs = self._start(
            "chat",
            self._chat_model,
            _preview_messages(messages),
            {"tools_offered": [t.name for t in tools]},
        )
        try:
            response = await self._inner.chat(messages, tools)
        except Exception as exc:
            self._finish(obs, error=type(exc).__name__)
            raise
        output = {
            "content": redact(response.content, PREVIEW_CHARS),
            "tool_calls": [c.name for c in response.tool_calls],
        }
        self._finish(obs, output=output, usage=response.usage)
        return response

    async def stream(self, messages: Sequence[ChatMessage]) -> AsyncIterator[str]:
        obs = self._start("stream", self._chat_model, _preview_messages(messages), {})
        inner = self._inner.stream(messages)
        preview, error = "", None
        try:
            async for token in inner:
                if len(preview) <= PREVIEW_CHARS:
                    preview += token
                yield token
        except BaseException as exc:  # includes client disconnect (GeneratorExit/cancel)
            error = type(exc).__name__
            raise
        finally:
            close = getattr(inner, "aclose", None)
            if close is not None:
                await close()  # release the provider's HTTP stream now, not at GC time
            self._finish(obs, output={"content": redact(preview, PREVIEW_CHARS)}, error=error)

    async def embed(self, texts: Sequence[str]) -> list[list[float]]:
        # Counts only: embedded text includes user questions, which may hold personal data.
        meta = {"texts": len(texts), "chars": sum(len(t) for t in texts)}
        obs = self._start("embed", self._embedding_model, meta, {})
        try:
            vectors = await self._inner.embed(texts)
        except Exception as exc:
            self._finish(obs, error=type(exc).__name__)
            raise
        self._finish(obs, output={"vectors": len(vectors)})
        return vectors

    async def aclose(self) -> None:
        close = getattr(self._inner, "aclose", None)
        if close is not None:
            await close()
        try:
            self._tracer.flush()
        except Exception:
            logger.warning("tracing flush failed", exc_info=True)

    # ---- fail-safe helpers: a tracing outage must never become a chat outage ------------

    def _start(
        self, name: str, model: str, input: Any, metadata: dict[str, Any]
    ) -> Observation | None:
        try:
            return self._tracer.start(name, model=model, input=input, metadata=metadata)
        except Exception:
            logger.warning("tracing start failed", extra={"operation": name}, exc_info=True)
            return None

    def _finish(
        self,
        obs: Observation | None,
        *,
        output: Any = None,
        usage: Usage | None = None,
        error: str | None = None,
    ) -> None:
        if obs is None:
            return
        try:
            obs.finish(output=output, usage=usage, error=error)
        except Exception:
            logger.warning("tracing finish failed", exc_info=True)


def _preview_messages(messages: Sequence[ChatMessage]) -> list[dict[str, Any]]:
    """Role + redacted, truncated content; tool calls by name only (no arguments)."""
    preview: list[dict[str, Any]] = []
    for m in messages:
        item: dict[str, Any] = {"role": m.role, "content": redact(m.content, PREVIEW_CHARS)}
        if m.tool_calls:
            item["tool_calls"] = [c.name for c in m.tool_calls]
        preview.append(item)
    return preview


# ---- Langfuse adapter: the only code that touches the SDK --------------------------------


class _LangfuseObservation:
    def __init__(self, generation: Any) -> None:
        self._generation = generation

    def finish(self, *, output: Any, usage: Usage | None, error: str | None) -> None:
        usage_details = (
            {"input": usage.prompt_tokens, "output": usage.completion_tokens} if usage else None
        )
        self._generation.update(
            output=output,
            usage_details=usage_details,
            level="ERROR" if error else None,
            status_message=error,
        )
        self._generation.end()


class LangfuseTracer:
    def __init__(self, client: Langfuse) -> None:
        self._client = client

    def start(self, name: str, *, model: str, input: Any, metadata: dict[str, Any]) -> Observation:
        request_id = request_id_var.get()
        context: TraceContext | None = (
            {"trace_id": Langfuse.create_trace_id(seed=request_id)} if request_id else None
        )
        generation = self._client.start_observation(
            trace_context=context,
            name=name,
            as_type="generation",
            model=model,
            input=input,
            metadata={**metadata, "request_id": request_id},
        )
        return _LangfuseObservation(generation)

    def flush(self) -> None:
        self._client.flush()


def build_langfuse_tracer(settings: Settings) -> LangfuseTracer | None:
    """Return a tracer only when both Langfuse keys are set; otherwise None (tracing off)."""
    public = (settings.langfuse_public_key or "").strip()
    secret = (
        settings.langfuse_secret_key.get_secret_value().strip()
        if settings.langfuse_secret_key
        else ""
    )
    if not public or not secret:
        return None
    client = Langfuse(
        public_key=public,
        secret_key=secret,
        base_url=settings.langfuse_base_url,
        environment=settings.app_env,
    )
    return LangfuseTracer(client)
