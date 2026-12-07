"""POST /chat/stream: read and parse the SSE stream (Postgres + FakeLLMClient)."""

import json
from typing import Any
from uuid import uuid4

import httpx
from sqlalchemy.ext.asyncio import AsyncSession

from app.llm import ChatResponse, FakeLLMClient, LLMClient, ToolCall
from app.services.chat import ChatReply, ChatService, answer_events
from tests.test_answering import SOURCES, make_service
from tests.test_ask_api import DownLLM
from tests.test_chat_api import make_app

Event = tuple[str, dict[str, Any]]


def parse_sse(body: str) -> list[Event]:
    """Minimal SSE parser: blank-line separated blocks of `event:` and `data:` lines."""
    events: list[Event] = []
    for block in body.replace("\r\n", "\n").split("\n\n"):
        fields = dict(
            line.split(": ", 1) for line in block.splitlines() if not line.startswith(":")
        )
        if "event" in fields:
            events.append((fields["event"], json.loads(fields["data"])))
    return events


async def stream(session: AsyncSession, llm: LLMClient, payload: dict[str, Any]) -> list[Event]:
    service = ChatService(session, make_service(llm, SOURCES), max_messages=6, max_chars=4000)
    transport = httpx.ASGITransport(app=make_app(service))
    async with (
        httpx.AsyncClient(transport=transport, base_url="http://t") as client,
        client.stream("POST", "/chat/stream", json=payload) as response,
    ):
        assert response.status_code == 200
        assert response.headers["content-type"].startswith("text/event-stream")
        return parse_sse("".join([chunk async for chunk in response.aiter_text()]))


def test_answer_events_rebuild_the_exact_answer() -> None:
    reply = ChatReply(
        answer="Returns  within\n30 days [1].",
        citations=[],
        refused=False,
        kind="answer",
        conversation_id=uuid4(),
    )

    events = answer_events(reply)

    assert "".join(d["text"] for e, d in events if e == "token") == reply.answer
    assert [e for e, _ in events][-1] == "done"


async def test_stream_sends_tokens_then_citations_then_done(db_session: AsyncSession) -> None:
    llm = FakeLLMClient([ChatResponse(content="Returns within 30 days [1].")])

    events = await stream(db_session, llm, {"message": "Return window?"})

    names = [e for e, _ in events]
    assert names == ["token"] * 5 + ["citation", "done"]
    assert "".join(d["text"] for e, d in events if e == "token") == "Returns within 30 days [1]."
    assert events[5][1]["document_name"] == "returns.md"
    done = events[-1][1]
    assert done["kind"] == "answer" and done["refused"] is False
    assert done["conversation_id"]


async def test_stream_sends_a_handoff_event(db_session: AsyncSession) -> None:
    handoff = ToolCall(id="h1", name="create_handoff", arguments={})
    llm = FakeLLMClient([ChatResponse(tool_calls=[handoff])])

    events = await stream(db_session, llm, {"message": "A person please"})

    assert ("handoff", {"ticket_id": 101}) in events  # FakeTickets numbers from 101
    assert events[-1][1]["kind"] == "handoff"


async def test_stream_reports_failures_as_error_events(db_session: AsyncSession) -> None:
    down = await stream(db_session, DownLLM(), {"message": "Refund time?"})
    missing = await stream(
        db_session, FakeLLMClient(), {"conversation_id": str(uuid4()), "message": "hi"}
    )

    assert [e for e, _ in down] == ["error"] and down[0][1]["code"] == "llm_unavailable"
    assert missing == [
        ("error", {"code": "conversation_not_found", "message": "conversation not found"})
    ]


async def test_blank_message_is_rejected_before_the_stream_starts(
    db_session: AsyncSession,
) -> None:
    service = ChatService(
        db_session, make_service(FakeLLMClient(), SOURCES), max_messages=6, max_chars=4000
    )
    transport = httpx.ASGITransport(app=make_app(service))
    async with httpx.AsyncClient(transport=transport, base_url="http://t") as client:
        response = await client.post("/chat/stream", json={"message": "   "})

    assert response.status_code == 422
