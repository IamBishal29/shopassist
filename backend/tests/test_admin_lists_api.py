"""GET /admin/conversations and /admin/tickets: auth, keyset paging, redacted previews."""

from collections.abc import AsyncIterator
from uuid import UUID

import httpx
import pytest
from pydantic import SecretStr
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.db.repositories import ConversationRepository
from app.db.session import get_session
from app.main import create_app
from app.services.handoff import HandoffService

ADMIN = {"X-Admin-Key": "test-admin-key"}
pytestmark = pytest.mark.db


@pytest.fixture
async def client(db_session: AsyncSession) -> AsyncIterator[httpx.AsyncClient]:
    app = create_app()

    async def session_override() -> AsyncIterator[AsyncSession]:
        yield db_session

    app.dependency_overrides[get_session] = session_override
    app.dependency_overrides[get_settings] = lambda: Settings(admin_key=SecretStr("test-admin-key"))
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        yield client


async def chat(session: AsyncSession, *turns: str) -> UUID:
    repo = ConversationRepository(session)
    conversation_id = await repo.create()
    for text in turns:
        await repo.add_message(conversation_id, "user", text)
        await repo.add_message(conversation_id, "assistant", "ok", "answer")
    return conversation_id


@pytest.mark.parametrize("path", ["/admin/conversations", "/admin/tickets"])
async def test_lists_require_the_admin_key(client: httpx.AsyncClient, path: str) -> None:
    assert (await client.get(path)).status_code == 401
    assert (await client.get(path, headers={"X-Admin-Key": "wrong"})).status_code == 401


@pytest.mark.parametrize("query", ["limit=0", "limit=101", "cursor=0", "status=pending"])
async def test_tickets_reject_bad_paging_or_status(client: httpx.AsyncClient, query: str) -> None:
    assert (await client.get(f"/admin/tickets?{query}", headers=ADMIN)).status_code == 422


async def test_conversations_page_by_latest_activity(
    client: httpx.AsyncClient, db_session: AsyncSession
) -> None:
    old = await chat(db_session, "Where is order 1035? call me [phone]")
    middle = await chat(db_session, "Refund time?")
    newest = await chat(db_session, "Do you deliver outside Dhaka?")
    await ConversationRepository(db_session).add_message(old, "user", "still there?")  # bumps it
    ticket = await HandoffService(db_session).open_ticket("user_request", "a person", middle)

    first = (await client.get("/admin/conversations?limit=2", headers=ADMIN)).json()
    second = (
        await client.get(
            f"/admin/conversations?limit=2&cursor={first['next_cursor']}", headers=ADMIN
        )
    ).json()

    assert [c["id"] for c in first["items"]] == [str(old), str(newest)]
    assert first["items"][0]["preview"] == "Where is order 1035? call me [phone]"
    assert first["items"][0]["message_count"] == 3
    assert [c["id"] for c in second["items"]] == [str(middle)]
    assert second["items"][0]["ticket_ids"] == [ticket]
    assert second["next_cursor"] is None


async def test_tickets_filter_by_status_and_page_newest_first(
    client: httpx.AsyncClient, db_session: AsyncSession
) -> None:
    handoff = HandoffService(db_session)
    ids = [await handoff.open_ticket("no_answer", f"question {i}") for i in range(3)]

    first = (await client.get("/admin/tickets?limit=2", headers=ADMIN)).json()
    rest = (
        await client.get(f"/admin/tickets?limit=2&cursor={first['next_cursor']}", headers=ADMIN)
    ).json()
    closed = (await client.get("/admin/tickets?status=closed", headers=ADMIN)).json()

    assert [t["id"] for t in first["items"]] == [ids[2], ids[1]]
    assert [t["id"] for t in rest["items"]] == [ids[0]] and rest["next_cursor"] is None
    assert first["items"][0]["question"] == "question 2"
    assert closed == {"items": [], "next_cursor": None}
