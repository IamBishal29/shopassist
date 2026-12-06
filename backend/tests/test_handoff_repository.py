import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import HandoffTicket
from app.db.repositories import HandoffRepository
from app.services.handoff import HandoffService

pytestmark = pytest.mark.db


async def test_create_returns_an_open_ticket(db_session: AsyncSession) -> None:
    ticket = await HandoffRepository(db_session).create("max_steps", "Where is order 1042?")

    assert ticket.id > 0 and ticket.status == "open" and ticket.reason == "max_steps"
    assert ticket.created_at is not None


async def test_service_masks_personal_data_and_caps_length(db_session: AsyncSession) -> None:
    question = "Call me on 01712345678 or mail rahim@example.com. " + "x" * 900

    ticket_id = await HandoffService(db_session).open_ticket("user_request", question)

    stored = await db_session.get(HandoffTicket, ticket_id)
    assert stored is not None
    assert "01712345678" not in stored.question and "rahim@example.com" not in stored.question
    assert "[phone]" in stored.question and "[email]" in stored.question
    assert len(stored.question) <= 500


async def test_database_rejects_an_unknown_reason(db_session: AsyncSession) -> None:
    db_session.add(HandoffTicket(reason="because", question="q"))

    with pytest.raises(IntegrityError):
        await db_session.flush()
