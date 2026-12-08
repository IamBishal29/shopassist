"""TracingLLMClient: pass-through behaviour, redaction, fail-safety and the no-op path."""

from collections.abc import AsyncIterator, Sequence
from dataclasses import dataclass, field
from typing import Any

import pytest
from pydantic import SecretStr

from app.core.config import Settings
from app.llm import factory
from app.llm.base import ChatMessage, ChatResponse, ToolCall, ToolSpec, Usage
from app.llm.fake import FakeLLMClient
from app.llm.gemini import GeminiClient
from app.llm.tracing import Observation, TracingLLMClient, build_langfuse_tracer


@dataclass
class Recorded:
    name: str
    model: str
    input: Any
    metadata: dict[str, Any]
    output: Any = None
    usage: Usage | None = None
    error: str | None = None
    finished: bool = False

    def finish(self, *, output: Any, usage: Usage | None, error: str | None) -> None:
        self.output, self.usage, self.error, self.finished = output, usage, error, True


@dataclass
class FakeTracer:
    records: list[Recorded] = field(default_factory=list)
    flushed: bool = False

    def start(self, name: str, *, model: str, input: Any, metadata: dict[str, Any]) -> Observation:
        record = Recorded(name, model, input, metadata)
        self.records.append(record)
        return record

    def flush(self) -> None:
        self.flushed = True


class BrokenTracer:
    def start(self, name: str, *, model: str, input: Any, metadata: dict[str, Any]) -> Observation:
        raise RuntimeError("langfuse is down")

    def flush(self) -> None:
        raise RuntimeError("langfuse is down")


class FailingLLM(FakeLLMClient):
    async def chat(
        self, messages: Sequence[ChatMessage], tools: Sequence[ToolSpec] = ()
    ) -> ChatResponse:
        raise TimeoutError("provider timeout with secret details")

    async def stream(self, messages: Sequence[ChatMessage]) -> AsyncIterator[str]:
        yield "partial "
        raise TimeoutError("cut")


def traced(inner: FakeLLMClient, tracer: Any) -> TracingLLMClient:
    return TracingLLMClient(inner, tracer, chat_model="chat-m", embedding_model="embed-m")


def no_langfuse(**kwargs: Any) -> Settings:
    # Explicit None so a developer's real keys in backend/.env never leak into tests.
    return Settings(langfuse_public_key=None, langfuse_secret_key=None, **kwargs)


# ---- no-op path ------------------------------------------------------------------------


def test_no_tracer_without_both_keys() -> None:
    assert build_langfuse_tracer(no_langfuse()) is None
    only_public = Settings(langfuse_public_key="pk", langfuse_secret_key=None)
    assert build_langfuse_tracer(only_public) is None
    blank = Settings(langfuse_public_key=" ", langfuse_secret_key=SecretStr("sk"))
    assert build_langfuse_tracer(blank) is None


def test_factory_returns_unwrapped_client_when_tracing_off() -> None:
    client = factory.get_llm_client(no_langfuse(gemini_api_key=SecretStr("k")))
    assert isinstance(client, GeminiClient)


def test_factory_wraps_client_when_tracer_available(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(factory, "build_langfuse_tracer", lambda settings: FakeTracer())
    client = factory.get_llm_client(no_langfuse(gemini_api_key=SecretStr("k")))
    assert isinstance(client, TracingLLMClient)


# ---- decorator behaviour ----------------------------------------------------------------


async def test_chat_passes_through_and_records_redacted_call() -> None:
    reply = ChatResponse(
        content="Order 1031 has shipped.",
        tool_calls=[ToolCall(id="1", name="get_order_status", arguments={"order_id": 1031})],
        usage=Usage(prompt_tokens=120, completion_tokens=8),
    )
    tracer = FakeTracer()
    client = traced(FakeLLMClient([reply]), tracer)
    tool = ToolSpec(name="get_order_status", description="d", parameters={})

    result = await client.chat(
        [ChatMessage(role="user", content="I am jo@example.com, call +1 555 123 4567")], [tool]
    )

    assert result == reply  # unchanged for the caller
    [rec] = tracer.records
    assert (rec.name, rec.model, rec.finished) == ("chat", "chat-m", True)
    sent = str(rec.input)
    assert "jo@example.com" not in sent and "[email]" in sent and "[phone]" in sent
    assert rec.metadata == {"tools_offered": ["get_order_status"]}
    assert rec.output == {"content": "Order 1031 has shipped.", "tool_calls": ["get_order_status"]}
    assert "1031" not in str(rec.input)  # tool arguments are never sent
    assert rec.usage == Usage(prompt_tokens=120, completion_tokens=8)


async def test_long_text_is_truncated() -> None:
    tracer = FakeTracer()
    client = traced(FakeLLMClient([ChatResponse(content="ok")]), tracer)
    await client.chat([ChatMessage(role="user", content="x" * 5000)])
    assert len(tracer.records[0].input[0]["content"]) <= 201


async def test_chat_error_is_recorded_and_reraised() -> None:
    tracer = FakeTracer()
    with pytest.raises(TimeoutError):
        await traced(FailingLLM(), tracer).chat([ChatMessage(role="user", content="hi")])
    # Exception type only: messages can carry provider details or user text.
    assert tracer.records[0].error == "TimeoutError"


async def test_tracer_failure_never_breaks_the_call() -> None:
    client = traced(FakeLLMClient([ChatResponse(content="still works")]), BrokenTracer())
    result = await client.chat([ChatMessage(role="user", content="hi")])
    assert result.content == "still works"
    await client.aclose()  # flush failure is logged, not raised


async def test_stream_yields_same_tokens_and_records_preview() -> None:
    tracer = FakeTracer()
    client = traced(FakeLLMClient([ChatResponse(content="Returns take 30 days")]), tracer)

    tokens = [t async for t in client.stream([ChatMessage(role="user", content="returns?")])]

    assert "".join(tokens) == "Returns take 30 days "
    rec = tracer.records[-1]  # FakeLLMClient.stream calls chat internally (untraced)
    assert (rec.name, rec.error) == ("stream", None)
    assert rec.output == {"content": "Returns take 30 days"}


async def test_stream_error_midway_is_recorded() -> None:
    tracer = FakeTracer()
    tokens: list[str] = []
    with pytest.raises(TimeoutError):
        async for t in traced(FailingLLM(), tracer).stream([ChatMessage(role="user", content="q")]):
            tokens.append(t)
    assert tokens == ["partial "]
    assert tracer.records[0].error == "TimeoutError" and tracer.records[0].finished


async def test_embed_sends_counts_never_text() -> None:
    tracer = FakeTracer()
    vectors = await traced(FakeLLMClient(), tracer).embed(["my email is jo@example.com", "b"])
    assert len(vectors) == 2
    rec = tracer.records[0]
    assert rec.model == "embed-m" and "jo@" not in str(rec.input) + str(rec.output)
    assert rec.input == {"texts": 2, "chars": 27} and rec.output == {"vectors": 2}


async def test_aclose_flushes_tracer() -> None:
    tracer = FakeTracer()
    await traced(FakeLLMClient(), tracer).aclose()
    assert tracer.flushed
