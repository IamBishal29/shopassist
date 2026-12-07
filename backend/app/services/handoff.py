"""Open hand-off tickets: the unit of work around HandoffRepository."""

from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import redact
from app.db.models import QUESTION_MAX_CHARS
from app.db.repositories import HandoffRepository
from app.db.types import HandoffReason


class HandoffService:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def open_ticket(
        self, reason: HandoffReason, question: str, conversation_id: UUID | None = None
    ) -> int:
        """Store the question with emails and phone numbers masked; return the ticket id."""
        ticket = await HandoffRepository(self._session).create(
            reason, redact(question, max_chars=QUESTION_MAX_CHARS - 1), conversation_id
        )
        await self._session.commit()
        return ticket.id
