"""Data access for documents and chunks. Returns Pydantic models, never ORM objects.

Repositories flush but never commit: the caller owns the transaction (unit of work), so a
document and all its chunks are saved together or not at all.
"""

import uuid
from collections.abc import Sequence
from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import Select, delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from app.db.models import (
    QUESTION_MAX_CHARS,
    Chunk,
    Conversation,
    Document,
    HandoffTicket,
    Message,
    Order,
)
from app.db.types import HandoffReason, MessageRole, OrderStatus, PaymentMethod, TicketStatus
from app.llm.base import EMBEDDING_DIMENSIONS


class DuplicateDocumentError(Exception):
    def __init__(self, sha256: str) -> None:
        super().__init__(f"document with sha256 {sha256[:12]}… already exists")
        self.sha256 = sha256


class NewChunk(BaseModel):
    text: str = Field(min_length=1)
    embedding: list[float]

    @field_validator("embedding")
    @classmethod
    def _check_dimension(cls, value: list[float]) -> list[float]:
        if len(value) != EMBEDDING_DIMENSIONS:
            raise ValueError(f"embedding must have {EMBEDDING_DIMENSIONS} values, got {len(value)}")
        return value


class DocumentOut(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: int
    name: str
    sha256: str
    created_at: datetime
    chunk_count: int


class ChunkOut(BaseModel):
    model_config = ConfigDict(frozen=True, from_attributes=True)

    id: int
    document_id: int
    ordinal: int
    text: str


class DocumentRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_by_sha256(self, sha256: str) -> DocumentOut | None:
        row = (await self._session.execute(_with_counts().where(Document.sha256 == sha256))).first()
        return _to_out(row[0], row[1]) if row else None

    async def create_with_chunks(
        self, *, name: str, sha256: str, chunks: Sequence[NewChunk]
    ) -> DocumentOut:
        """Insert a document and its chunks (ordinal = list position). Caller commits."""
        document = Document(
            name=name,
            sha256=sha256,
            chunks=[
                Chunk(ordinal=i, text=c.text, embedding=c.embedding) for i, c in enumerate(chunks)
            ],
        )
        try:
            # Savepoint: a duplicate (e.g. two concurrent uploads) rolls back only this insert,
            # and the session stays usable for the caller.
            async with self._session.begin_nested():
                self._session.add(document)
        except IntegrityError as exc:
            raise DuplicateDocumentError(sha256) from exc
        await self._session.refresh(document, ["created_at"])
        return DocumentOut(
            id=document.id,
            name=document.name,
            sha256=document.sha256,
            created_at=document.created_at,
            chunk_count=len(chunks),
        )

    async def list_documents(self) -> list[DocumentOut]:
        query = _with_counts().order_by(Document.created_at.desc(), Document.id.desc())
        rows = (await self._session.execute(query)).all()
        return [_to_out(document, count) for document, count in rows]

    async def list_chunks(self, document_id: int) -> list[ChunkOut]:
        query = select(Chunk).where(Chunk.document_id == document_id).order_by(Chunk.ordinal)
        return [ChunkOut.model_validate(c) for c in (await self._session.scalars(query)).all()]

    async def delete(self, document_id: int) -> bool:
        """Delete a document; its chunks go with it (ON DELETE CASCADE)."""
        result = await self._session.execute(delete(Document).where(Document.id == document_id))
        return bool(getattr(result, "rowcount", 0))


def _with_counts() -> Select[Document, int]:
    return (
        select(Document, func.count(Chunk.id))
        .outerjoin(Chunk, Chunk.document_id == Document.id)
        .group_by(Document.id)
    )


def _to_out(document: Document, chunk_count: int) -> DocumentOut:
    return DocumentOut(
        id=document.id,
        name=document.name,
        sha256=document.sha256,
        created_at=document.created_at,
        chunk_count=chunk_count,
    )


class OrderOut(BaseModel):
    model_config = ConfigDict(frozen=True, from_attributes=True)

    id: int
    status: OrderStatus
    payment_method: PaymentMethod
    total_bdt: int
    item_count: int
    city: str
    courier: str | None
    tracking_code: str | None
    placed_at: datetime
    estimated_delivery: date | None
    delivered_at: datetime | None


class OrderRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get(self, order_id: int) -> OrderOut | None:
        order = await self._session.get(Order, order_id)
        return OrderOut.model_validate(order) if order else None


class TicketOut(BaseModel):
    model_config = ConfigDict(frozen=True, from_attributes=True)

    id: int
    reason: HandoffReason
    status: TicketStatus
    question: str
    conversation_id: uuid.UUID | None
    created_at: datetime


class HandoffRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def create(
        self, reason: HandoffReason, question: str, conversation_id: uuid.UUID | None = None
    ) -> TicketOut:
        """Insert an open ticket. The caller redacts the question and commits."""
        ticket = HandoffTicket(
            reason=reason, question=question[:QUESTION_MAX_CHARS], conversation_id=conversation_id
        )
        self._session.add(ticket)
        await self._session.flush()
        await self._session.refresh(ticket)  # load server defaults (status, created_at)
        return TicketOut.model_validate(ticket)


class MessageOut(BaseModel):
    model_config = ConfigDict(frozen=True, from_attributes=True)

    id: int
    role: MessageRole
    content: str
    kind: str | None
    created_at: datetime


class ConversationRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def create(self) -> uuid.UUID:
        conversation = Conversation()
        self._session.add(conversation)
        await self._session.flush()  # the row must exist before messages or tickets point to it
        return conversation.id

    async def exists(self, conversation_id: uuid.UUID) -> bool:
        return await self._session.get(Conversation, conversation_id) is not None

    async def add_message(
        self,
        conversation_id: uuid.UUID,
        role: MessageRole,
        content: str,
        kind: str | None = None,
    ) -> None:
        """Append a message. The caller redacts user text and commits."""
        self._session.add(
            Message(conversation_id=conversation_id, role=role, content=content, kind=kind)
        )
        await self._session.flush()

    async def recent_messages(self, conversation_id: uuid.UUID, limit: int) -> list[MessageOut]:
        """The last `limit` messages, oldest first (ordered by id: see Message)."""
        query = (
            select(Message)
            .where(Message.conversation_id == conversation_id)
            .order_by(Message.id.desc())
            .limit(limit)
        )
        rows = (await self._session.scalars(query)).all()
        return [MessageOut.model_validate(m) for m in reversed(rows)]


PREVIEW_CHARS = 120


class Page[T](BaseModel):
    """Keyset page: pass `next_cursor` back as `cursor` for older items; None = the end."""

    items: list[T]
    next_cursor: int | None


class ConversationSummary(BaseModel):
    id: uuid.UUID
    started_at: datetime
    last_message_at: datetime
    message_count: int
    preview: str  # first user message, already redacted when stored
    ticket_ids: list[int]


class AdminListRepository:
    """Read-only admin lists, newest first, with keyset (cursor) pagination.

    A cursor is an id ("older than this"), not an offset: new chats arriving while the
    admin pages do not shift rows, and the query walks an index instead of skipping rows.
    """

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def tickets(
        self, status: TicketStatus, limit: int, cursor: int | None = None
    ) -> Page[TicketOut]:
        query = select(HandoffTicket).where(HandoffTicket.status == status)
        if cursor is not None:
            query = query.where(HandoffTicket.id < cursor)
        # Fetch one extra row: it tells us whether another page exists.
        rows = (
            await self._session.scalars(query.order_by(HandoffTicket.id.desc()).limit(limit + 1))
        ).all()
        items = [TicketOut.model_validate(t) for t in rows[:limit]]
        return Page(items=items, next_cursor=items[-1].id if len(rows) > limit else None)

    async def conversations(
        self, limit: int, cursor: int | None = None
    ) -> Page[ConversationSummary]:
        # Ordered by the newest message id: unique and increasing, so the cursor is exact.
        last_id = func.max(Message.id)
        # An alias: the outer query also uses messages, and without one SQLAlchemy would
        # correlate both tables to the outer query and leave this subquery with no FROM.
        first = aliased(Message)
        first_user_message = (
            select(first.content)
            .where(first.conversation_id == Conversation.id, first.role == "user")
            .order_by(first.id)
            .limit(1)
            .correlate(Conversation)
            .scalar_subquery()
        )
        query = (
            select(
                Conversation.id,
                Conversation.created_at,
                last_id,
                func.max(Message.created_at),
                func.count(Message.id),
                first_user_message,
            )
            .join(Message, Message.conversation_id == Conversation.id)  # empty chats skipped
            .group_by(Conversation.id)
        )
        if cursor is not None:
            query = query.having(last_id < cursor)
        rows = (await self._session.execute(query.order_by(last_id.desc()).limit(limit + 1))).all()
        page = rows[:limit]
        tickets = await self._ticket_ids([row[0] for row in page])
        items = [
            ConversationSummary(
                id=conversation_id,
                started_at=started_at,
                last_message_at=last_at,
                message_count=count,
                preview=_preview(preview),
                ticket_ids=tickets.get(conversation_id, []),
            )
            for conversation_id, started_at, _, last_at, count, preview in page
        ]
        return Page(items=items, next_cursor=page[-1][2] if len(rows) > limit else None)

    async def _ticket_ids(self, conversation_ids: list[uuid.UUID]) -> dict[uuid.UUID, list[int]]:
        """Ticket ids for a whole page in one query (not one query per row: N+1)."""
        if not conversation_ids:
            return {}
        query = (
            select(HandoffTicket.conversation_id, HandoffTicket.id)
            .where(HandoffTicket.conversation_id.in_(conversation_ids))
            .order_by(HandoffTicket.id)
        )
        found: dict[uuid.UUID, list[int]] = {}
        for conversation_id, ticket_id in (await self._session.execute(query)).all():
            if conversation_id is not None:
                found.setdefault(conversation_id, []).append(ticket_id)
        return found


def _preview(text: str | None) -> str:
    text = " ".join((text or "").split())
    return text if len(text) <= PREVIEW_CHARS else text[: PREVIEW_CHARS - 1] + "…"
