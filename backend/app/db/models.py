"""ORM models. Used only inside app/db; services receive Pydantic models from repositories."""

from datetime import date, datetime
from typing import get_args

from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.db.types import HandoffReason, OrderStatus, PaymentMethod, TicketStatus
from app.llm.base import EMBEDDING_DIMENSIONS

QUESTION_MAX_CHARS = 500


class Document(Base):
    __tablename__ = "documents"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(255))
    # Hex SHA-256 of the uploaded bytes: the same file is stored once (idempotent upload).
    sha256: Mapped[str] = mapped_column(String(64), unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    chunks: Mapped[list["Chunk"]] = relationship(
        back_populates="document", cascade="all, delete-orphan", passive_deletes=True
    )


class Chunk(Base):
    __tablename__ = "chunks"
    __table_args__ = (UniqueConstraint("document_id", "ordinal"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    document_id: Mapped[int] = mapped_column(ForeignKey("documents.id", ondelete="CASCADE"))
    ordinal: Mapped[int]  # position within the document, for citations and neighbours
    text: Mapped[str] = mapped_column(Text)
    embedding: Mapped[list[float]] = mapped_column(Vector(EMBEDDING_DIMENSIONS))

    document: Mapped[Document] = relationship(back_populates="chunks")


def _one_of(column: str, values: tuple[str, ...]) -> str:
    return f"{column} IN ({', '.join(repr(v) for v in values)})"


class Order(Base):
    """Seeded demo orders. Deliberately no customer name, phone or address (no PII)."""

    __tablename__ = "orders"
    __table_args__ = (
        CheckConstraint(_one_of("status", get_args(OrderStatus)), name="ck_orders_status"),
        CheckConstraint(
            _one_of("payment_method", get_args(PaymentMethod)), name="ck_orders_payment_method"
        ),
        CheckConstraint("total_bdt >= 0", name="ck_orders_total"),
        CheckConstraint("item_count >= 1", name="ck_orders_items"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=False)  # the order number
    status: Mapped[str] = mapped_column(String(32))
    payment_method: Mapped[str] = mapped_column(String(16))
    total_bdt: Mapped[int]
    item_count: Mapped[int]
    city: Mapped[str] = mapped_column(String(64))
    courier: Mapped[str | None] = mapped_column(String(64))
    tracking_code: Mapped[str | None] = mapped_column(String(64))
    placed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    estimated_delivery: Mapped[date | None] = mapped_column(Date)
    delivered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class HandoffTicket(Base):
    """A question handed to a human. Stores the redacted question only, never raw text."""

    __tablename__ = "handoff_tickets"
    __table_args__ = (
        CheckConstraint(_one_of("reason", get_args(HandoffReason)), name="ck_handoff_reason"),
        CheckConstraint(_one_of("status", get_args(TicketStatus)), name="ck_handoff_status"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    reason: Mapped[str] = mapped_column(String(32))
    status: Mapped[str] = mapped_column(String(16), server_default="open")
    question: Mapped[str] = mapped_column(String(QUESTION_MAX_CHARS))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
