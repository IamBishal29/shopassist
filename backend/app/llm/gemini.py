"""Gemini through its OpenAI-compatible REST API (plain httpx, no provider SDK).

Because the wire format is OpenAI's, the same class works for other compatible providers
by changing `base_url` and the model names.
"""

import asyncio
import json
import logging
import re
import time
from collections.abc import AsyncIterator, Sequence
from types import TracebackType
from typing import Any, Self

import httpx

from app.llm.base import EMBEDDING_DIMENSIONS, ChatMessage, ChatResponse, ToolCall, ToolSpec, Usage
from app.llm.errors import LLMHTTPError, LLMResponseError
from app.llm.retry import Sleep, with_retry

logger = logging.getLogger(__name__)

EMBED_BATCH_SIZE = 100


class GeminiClient:
    def __init__(
        self,
        *,
        api_key: str,
        base_url: str,
        chat_model: str,
        embedding_model: str,
        embedding_dimensions: int = EMBEDDING_DIMENSIONS,
        timeout_seconds: float = 30.0,
        max_retries: int = 3,
        transport: httpx.AsyncBaseTransport | None = None,  # tests inject MockTransport
        sleep: Sleep = asyncio.sleep,
    ) -> None:
        self.chat_model = chat_model
        self.embedding_model = embedding_model
        self.embedding_dimensions = embedding_dimensions
        self._max_retries = max_retries
        self._sleep = sleep
        self._http = httpx.AsyncClient(
            base_url=base_url,
            headers={"Authorization": f"Bearer {api_key}"},
            timeout=httpx.Timeout(timeout_seconds, connect=5.0),
            transport=transport,
        )

    async def aclose(self) -> None:
        await self._http.aclose()

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        await self.aclose()

    # ---- LLMClient protocol -------------------------------------------------------------

    async def chat(
        self, messages: Sequence[ChatMessage], tools: Sequence[ToolSpec] = ()
    ) -> ChatResponse:
        payload: dict[str, Any] = {
            "model": self.chat_model,
            "messages": [_to_wire(m) for m in messages],
        }
        if tools:
            payload["tools"] = [{"type": "function", "function": t.model_dump()} for t in tools]
        start = time.perf_counter()
        data, attempts = await self._post("chat/completions", payload, "chat")
        try:
            message = data["choices"][0]["message"]
            response = ChatResponse(
                content=message.get("content") or "",
                tool_calls=[_parse_tool_call(c) for c in message.get("tool_calls") or []],
                usage=_parse_usage(data.get("usage")),
            )
        except (KeyError, IndexError, TypeError) as exc:
            raise LLMResponseError(f"unexpected chat response shape: {exc!r}") from exc
        self._log("chat", self.chat_model, response.usage, start, attempts)
        return response

    async def stream(self, messages: Sequence[ChatMessage]) -> AsyncIterator[str]:
        payload = {
            "model": self.chat_model,
            "messages": [_to_wire(m) for m in messages],
            "stream": True,
            "stream_options": {"include_usage": True},
        }
        start = time.perf_counter()

        async def open_stream() -> httpx.Response:
            request = self._http.build_request("POST", "chat/completions", json=payload)
            response = await self._http.send(request, stream=True)
            if response.status_code >= 400:
                await response.aread()
                await response.aclose()
                raise _http_error(response)
            return response

        # Retry only while opening: once tokens reach the user, a retry would repeat text.
        response, attempts = await with_retry(
            open_stream, max_retries=self._max_retries, operation="stream", sleep=self._sleep
        )
        usage = Usage()
        try:
            async for line in response.aiter_lines():
                if not line.startswith("data:"):
                    continue  # SSE comments / keep-alives / blank separators
                data = line.removeprefix("data:").strip()
                if data == "[DONE]":
                    break
                chunk = _loads(data, "stream chunk")
                if chunk.get("usage"):
                    usage = _parse_usage(chunk["usage"])
                for choice in chunk.get("choices") or []:
                    text = (choice.get("delta") or {}).get("content")
                    if text:
                        yield text
        finally:
            await response.aclose()
        self._log("stream", self.chat_model, usage, start, attempts)

    async def embed(self, texts: Sequence[str]) -> list[list[float]]:
        vectors: list[list[float]] = []
        for i in range(0, len(texts), EMBED_BATCH_SIZE):
            batch = list(texts[i : i + EMBED_BATCH_SIZE])
            start = time.perf_counter()
            payload = {
                "model": self.embedding_model,
                "input": batch,
                "dimensions": self.embedding_dimensions,  # Matryoshka truncation server-side
            }
            data, attempts = await self._post("embeddings", payload, "embed")
            try:
                items = data["data"]
                # OpenAI sends "index"; Gemini's compatible endpoint omits it and returns
                # items in input order. Sort only when every item carries an index.
                if all("index" in item for item in items):
                    items = sorted(items, key=lambda d: d["index"])
                batch_vectors = [[float(x) for x in item["embedding"]] for item in items]
            except (KeyError, TypeError, ValueError) as exc:
                raise LLMResponseError(f"unexpected embeddings shape: {exc!r}") from exc
            if len(batch_vectors) != len(batch):
                raise LLMResponseError(
                    f"expected {len(batch)} embeddings, got {len(batch_vectors)}"
                )
            wrong = {len(v) for v in batch_vectors} - {self.embedding_dimensions}
            if wrong:
                # A wrong-size vector would break inserts or, worse, retrieval. Reject it here.
                raise LLMResponseError(
                    f"expected {self.embedding_dimensions}-dim embeddings, got {sorted(wrong)}"
                )
            vectors.extend(batch_vectors)
            self._log(
                "embed", self.embedding_model, _parse_usage(data.get("usage")), start, attempts
            )
        return vectors

    # ---- helpers ------------------------------------------------------------------------

    async def _post(
        self, path: str, payload: dict[str, Any], operation: str
    ) -> tuple[dict[str, Any], int]:
        async def call() -> dict[str, Any]:
            response = await self._http.post(path, json=payload)
            if response.status_code >= 400:
                raise _http_error(response)
            return _loads(response.text, operation)

        return await with_retry(
            call, max_retries=self._max_retries, operation=operation, sleep=self._sleep
        )

    def _log(self, operation: str, model: str, usage: Usage, start: float, attempts: int) -> None:
        logger.info(
            "llm call",
            extra={
                "operation": operation,
                "model": model,
                "prompt_tokens": usage.prompt_tokens,
                "completion_tokens": usage.completion_tokens,
                "latency_ms": round((time.perf_counter() - start) * 1000, 1),
                "attempts": attempts,
            },
        )


def _to_wire(message: ChatMessage) -> dict[str, Any]:
    wire: dict[str, Any] = {"role": message.role, "content": message.content}
    if message.tool_calls:
        if not message.content:
            wire["content"] = None  # an assistant turn that only calls tools has no text
        wire["tool_calls"] = [_tool_call_to_wire(c) for c in message.tool_calls]
    if message.tool_call_id:
        wire["tool_call_id"] = message.tool_call_id
    return wire


def _tool_call_to_wire(call: ToolCall) -> dict[str, Any]:
    wire: dict[str, Any] = {
        "id": call.id,
        "type": "function",
        "function": {"name": call.name, "arguments": json.dumps(call.arguments)},
    }
    if call.provider_data:
        # Gemini rejects a follow-up without the thought_signature it issued (HTTP 400).
        wire["extra_content"] = call.provider_data
    return wire


def _parse_tool_call(raw: dict[str, Any]) -> ToolCall:
    function = raw["function"]
    arguments = _loads(function.get("arguments") or "{}", f"arguments of {function['name']}")
    return ToolCall(
        id=raw.get("id") or function["name"],
        name=function["name"],
        arguments=arguments,
        provider_data=raw.get("extra_content") or None,
    )


def _parse_usage(raw: dict[str, Any] | None) -> Usage:
    if not raw:
        return Usage()
    return Usage(
        prompt_tokens=raw.get("prompt_tokens") or 0,
        completion_tokens=raw.get("completion_tokens") or 0,
    )


def _loads(text: str, what: str) -> dict[str, Any]:
    try:
        value = json.loads(text)
    except json.JSONDecodeError as exc:
        raise LLMResponseError(f"invalid JSON in {what}") from exc
    if not isinstance(value, dict):
        raise LLMResponseError(f"expected a JSON object in {what}")
    return value


def _http_error(response: httpx.Response) -> LLMHTTPError:
    retry_after: float | None = None
    header = response.headers.get("retry-after")
    if header:
        try:
            retry_after = float(header)
        except ValueError:
            retry_after = None  # HTTP-date form; fall back to our own backoff
    if retry_after is None and response.status_code == 429:
        retry_after = _google_retry_delay(response.text)
    return LLMHTTPError(response.status_code, response.text[:200], retry_after)


_RETRY_DELAY = re.compile(r'"retryDelay"\s*:\s*"(\d+(?:\.\d+)?)s"')


def _google_retry_delay(body: str) -> float | None:
    """Gemini sends its rate-limit hint in the JSON body (RetryInfo), not Retry-After."""
    match = _RETRY_DELAY.search(body)
    return float(match.group(1)) if match else None
