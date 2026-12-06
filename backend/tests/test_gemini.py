import json
import logging
from collections.abc import Callable

import httpx
import pytest

from app.core.logging import JsonFormatter
from app.llm import ChatMessage, ToolSpec
from app.llm.errors import LLMHTTPError, LLMResponseError
from app.llm.gemini import EMBED_BATCH_SIZE, GeminiClient

API_KEY = "test-key-NEVER-LOG-ME"
USER = [ChatMessage(role="user", content="hi")]
Handler = Callable[[httpx.Request], httpx.Response]


class Recorder:
    def __init__(self, *responses: httpx.Response | Exception) -> None:
        self.responses = list(responses)
        self.requests: list[httpx.Request] = []
        self.sleeps: list[float] = []

    def handler(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        item = self.responses.pop(0) if len(self.responses) > 1 else self.responses[0]
        if isinstance(item, Exception):
            raise item
        return item

    async def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)

    def client(self, max_retries: int = 3) -> GeminiClient:
        return GeminiClient(
            api_key=API_KEY,
            base_url="https://llm.test/v1/",
            chat_model="chat-model",
            embedding_model="embed-model",
            max_retries=max_retries,
            transport=httpx.MockTransport(self.handler),
            sleep=self.sleep,
        )


def chat_ok(message: dict[str, object], usage: dict[str, int] | None = None) -> httpx.Response:
    body = {"choices": [{"message": message}], "usage": usage or {}}
    return httpx.Response(200, json=body)


async def test_chat_sends_openai_payload_and_parses_answer_and_usage() -> None:
    rec = Recorder(chat_ok({"content": "pong"}, {"prompt_tokens": 7, "completion_tokens": 1}))
    tool = ToolSpec(name="get_order_status", description="d", parameters={"type": "object"})

    response = await rec.client().chat(USER, tools=[tool])

    sent = json.loads(rec.requests[0].content)
    assert rec.requests[0].url == "https://llm.test/v1/chat/completions"
    assert rec.requests[0].headers["Authorization"] == f"Bearer {API_KEY}"
    assert sent["model"] == "chat-model"
    assert sent["messages"] == [{"role": "user", "content": "hi"}]
    assert sent["tools"][0]["function"]["name"] == "get_order_status"
    assert response.content == "pong"
    assert (response.usage.prompt_tokens, response.usage.completion_tokens) == (7, 1)


async def test_chat_parses_tool_calls() -> None:
    call = {"id": "c1", "function": {"name": "get_order_status", "arguments": '{"order_id": 1042}'}}
    rec = Recorder(chat_ok({"content": None, "tool_calls": [call]}))

    response = await rec.client().chat(USER)

    assert response.content == ""
    assert response.tool_calls[0].name == "get_order_status"
    assert response.tool_calls[0].arguments == {"order_id": 1042}


async def test_chat_rejects_invalid_tool_argument_json() -> None:
    call = {"id": "c1", "function": {"name": "get_order_status", "arguments": "{order_id: 10"}}
    rec = Recorder(chat_ok({"tool_calls": [call]}))

    with pytest.raises(LLMResponseError, match="invalid JSON"):
        await rec.client().chat(USER)


async def test_retries_429_then_succeeds_and_honours_retry_after() -> None:
    rec = Recorder(
        httpx.Response(429, headers={"Retry-After": "2"}, json={"error": "rate limited"}),
        chat_ok({"content": "ok"}),
    )

    response = await rec.client().chat(USER)

    assert response.content == "ok"
    assert len(rec.requests) == 2
    assert len(rec.sleeps) == 1 and rec.sleeps[0] >= 2.0


@pytest.mark.parametrize("status", [400, 401, 403, 404])
async def test_does_not_retry_client_errors(status: int) -> None:
    rec = Recorder(httpx.Response(status, json={"error": "bad request"}))

    with pytest.raises(LLMHTTPError) as info:
        await rec.client().chat(USER)

    assert info.value.status_code == status
    assert len(rec.requests) == 1 and rec.sleeps == []


async def test_gives_up_after_max_retries_on_persistent_5xx() -> None:
    rec = Recorder(httpx.Response(503, text="overloaded"))

    with pytest.raises(LLMHTTPError):
        await rec.client(max_retries=2).chat(USER)

    assert len(rec.requests) == 3  # 1 try + 2 retries
    assert len(rec.sleeps) == 2


async def test_retries_timeouts() -> None:
    rec = Recorder(httpx.ReadTimeout("slow"), chat_ok({"content": "ok"}))

    assert (await rec.client().chat(USER)).content == "ok"
    assert len(rec.requests) == 2


def sse(*events: str) -> httpx.Response:
    body = "".join(f"data: {e}\n\n" for e in events)
    return httpx.Response(200, content=body.encode(), headers={"content-type": "text/event-stream"})


async def test_stream_yields_tokens_until_done_and_retries_on_open() -> None:
    rec = Recorder(
        httpx.Response(500, text="oops"),
        sse(
            json.dumps({"choices": [{"delta": {"content": "Your "}}]}),
            json.dumps({"choices": [{"delta": {"content": "order"}}]}),
            json.dumps({"choices": [], "usage": {"prompt_tokens": 5, "completion_tokens": 2}}),
            "[DONE]",
        ),
    )

    tokens = [t async for t in rec.client().stream(USER)]

    assert tokens == ["Your ", "order"]
    assert json.loads(rec.requests[1].content)["stream"] is True
    assert len(rec.sleeps) == 1


async def test_embed_batches_and_orders_by_index() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        inputs = json.loads(request.content)["input"]
        data = [{"index": i, "embedding": [float(len(t))]} for i, t in enumerate(inputs)]
        return httpx.Response(200, json={"data": list(reversed(data))})

    texts = ["x" * (i % 7) for i in range(EMBED_BATCH_SIZE + 5)]
    client = GeminiClient(
        api_key=API_KEY,
        base_url="https://llm.test/v1/",
        chat_model="c",
        embedding_model="e",
        embedding_dimensions=1,
        transport=httpx.MockTransport(handler),
    )

    vectors = await client.embed(texts)

    assert vectors == [[float(len(t))] for t in texts]


async def test_embed_rejects_wrong_vector_count() -> None:
    rec = Recorder(httpx.Response(200, json={"data": [{"index": 0, "embedding": [0.1]}]}))

    with pytest.raises(LLMResponseError, match="expected 2 embeddings"):
        await rec.client().embed(["a", "b"])


async def test_logs_token_usage_but_never_the_api_key(caplog: pytest.LogCaptureFixture) -> None:
    rec = Recorder(
        httpx.Response(429, json={"error": "slow down"}),
        chat_ok({"content": "ok"}, {"prompt_tokens": 3, "completion_tokens": 1}),
    )

    with caplog.at_level(logging.INFO):
        await rec.client().chat(USER)

    lines = [json.loads(JsonFormatter().format(r)) for r in caplog.records]
    call = next(line for line in lines if line["message"] == "llm call")
    assert call["prompt_tokens"] == 3 and call["attempts"] == 2
    assert API_KEY not in caplog.text and all(API_KEY not in json.dumps(x) for x in lines)


async def test_embed_requests_and_enforces_the_configured_dimension() -> None:
    rec = Recorder(httpx.Response(200, json={"data": [{"index": 0, "embedding": [0.1] * 3072}]}))

    with pytest.raises(LLMResponseError, match=r"expected 768-dim embeddings, got \[3072\]"):
        await rec.client().embed(["refund policy"])

    assert json.loads(rec.requests[0].content)["dimensions"] == 768


async def test_embed_accepts_gemini_items_without_index_in_input_order() -> None:
    # Regression: Gemini's OpenAI-compatible endpoint omits "index" (found by llm-check).
    rec = Recorder(
        httpx.Response(200, json={"data": [{"embedding": [0.1] * 768}, {"embedding": [0.2] * 768}]})
    )

    first, second = await rec.client().embed(["a", "b"])

    assert first[0] == 0.1 and second[0] == 0.2


async def test_tool_call_provider_data_round_trips_unchanged() -> None:
    # Regression: Gemini returns HTTP 400 if the thought_signature is not sent back.
    signature = {"google": {"thought_signature": "opaque-abc"}}
    call = {
        "id": "c1",
        "type": "function",
        "function": {"name": "get_order_status", "arguments": '{"order_id": 1042}'},
        "extra_content": signature,
    }
    rec = Recorder(chat_ok({"content": None, "tool_calls": [call]}), chat_ok({"content": "ok"}))
    client = rec.client()

    first = await client.chat(USER)
    await client.chat(
        [
            *USER,
            ChatMessage(role="assistant", tool_calls=first.tool_calls),
            ChatMessage(role="tool", tool_call_id="c1", content='{"status": "shipped"}'),
        ]
    )

    sent = json.loads(rec.requests[1].content)["messages"]
    assert sent[1]["content"] is None
    assert sent[1]["tool_calls"][0]["extra_content"] == signature
    assert sent[2] == {"role": "tool", "content": '{"status": "shipped"}', "tool_call_id": "c1"}


async def test_honours_gemini_retry_delay_from_the_json_body() -> None:
    # Gemini's free tier (15 requests/min) puts the hint in RetryInfo, not Retry-After.
    body = [
        {
            "error": {
                "code": 429,
                "details": [
                    {"@type": "type.googleapis.com/google.rpc.RetryInfo", "retryDelay": "12s"}
                ],
            }
        }
    ]
    rec = Recorder(httpx.Response(429, json=body), chat_ok({"content": "ok"}))

    assert (await rec.client().chat(USER)).content == "ok"
    assert rec.sleeps[0] >= 12.0
