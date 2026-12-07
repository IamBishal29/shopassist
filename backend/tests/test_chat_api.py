"""ChatService and POST /chat against Postgres (FakeLLMClient: no network)."""

from uuid import uuid4

import httpx
import pytest
from fastapi import FastAPI
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.chat import get_chat_service
from app.db.models import HandoffTicket
from app.db.repositories import ConversationRepository
from app.llm import ChatResponse, FakeLLMClient
from app.main import create_app
from app.services.chat import ChatService, ConversationNotFoundError
from app.services.handoff import HandoffService
from tests.test_answering import SOURCES, make_service
from tests.test_ask_api import DownLLM


def chat_service(session: AsyncSession, llm: FakeLLMClient, max_messages: int = 6) -> ChatService:
    return ChatService(
        session, make_service(llm, SOURCES), max_messages=max_messages, max_chars=4000
    )


async def test_recent_messages_are_the_newest_oldest_first(db_session: AsyncSession) -> None:
    repo = ConversationRepository(db_session)
    conversation_id = await repo.create()
    for i in range(5):
        await repo.add_message(conversation_id, "user" if i % 2 == 0 else "assistant", f"m{i}")

    recent = await repo.recent_messages(conversation_id, limit=3)

    assert [m.content for m in recent] == ["m2", "m3", "m4"]


async def test_reply_stores_the_turn_and_sends_history_next_time(
    db_session: AsyncSession,
) -> None:
    llm = FakeLLMClient(
        [ChatResponse(content="Returns within 30 days [1]."), ChatResponse(content="Yes [1].")]
    )
    service = chat_service(db_session, llm)

    first = await service.reply(None, "Return window? mail me at a@b.com")
    second = await service.reply(first.conversation_id, "Even for shoes?")

    assert second.conversation_id == first.conversation_id
    history = [(m.role, m.content) for m in llm.calls[1][1:-1]]  # between system and question
    assert history == [
        ("user", "Return window? mail me at [email]"),  # stored redacted
        ("assistant", "Returns within 30 days."),  # stale citation stripped
    ]
    stored = await ConversationRepository(db_session).recent_messages(first.conversation_id, 10)
    assert [(m.role, m.kind) for m in stored] == [
        ("user", None),
        ("assistant", "answer"),
        ("user", None),
        ("assistant", "answer"),
    ]


async def test_reply_rejects_an_unknown_conversation(db_session: AsyncSession) -> None:
    with pytest.raises(ConversationNotFoundError):
        await chat_service(db_session, FakeLLMClient()).reply(uuid4(), "hi")


async def test_llm_failure_stores_no_half_turn(db_session: AsyncSession) -> None:
    repo = ConversationRepository(db_session)
    conversation_id = await repo.create()
    service = ChatService(
        db_session, make_service(DownLLM(), SOURCES), max_messages=6, max_chars=4000
    )

    with pytest.raises(Exception, match="down"):
        await service.reply(conversation_id, "Refund time?")

    assert await repo.recent_messages(conversation_id, 10) == []


async def test_ticket_stores_its_conversation(db_session: AsyncSession) -> None:
    conversation_id = await ConversationRepository(db_session).create()

    ticket_id = await HandoffService(db_session).open_ticket(
        "user_request", "a person please", conversation_id
    )

    ticket = await db_session.scalar(select(HandoffTicket).where(HandoffTicket.id == ticket_id))
    assert ticket is not None and ticket.conversation_id == conversation_id


def make_app(service: ChatService) -> FastAPI:
    app = create_app()
    app.dependency_overrides[get_chat_service] = lambda: service
    return app


async def test_chat_endpoint_creates_then_continues(db_session: AsyncSession) -> None:
    llm = FakeLLMClient([ChatResponse(content="30 days [1]."), ChatResponse(content="Yes [1].")])
    app = make_app(chat_service(db_session, llm))
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
        first = await c.post("/chat", json={"message": "Return window?"})
        conversation_id = first.json()["conversation_id"]
        second = await c.post(
            "/chat", json={"conversation_id": conversation_id, "message": "Shoes too?"}
        )
        missing = await c.post("/chat", json={"conversation_id": str(uuid4()), "message": "hi"})
        bad_id = await c.post("/chat", json={"conversation_id": "42", "message": "hi"})
        blank = await c.post("/chat", json={"message": "   "})

    assert first.status_code == 200 and first.json()["citations"][0]["number"] == 1
    assert second.status_code == 200 and second.json()["conversation_id"] == conversation_id
    assert missing.status_code == 404
    assert bad_id.status_code == 422 and blank.status_code == 422
