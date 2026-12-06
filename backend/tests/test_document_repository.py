import pytest
from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Chunk, Document
from app.db.repositories import (
    DocumentOut,
    DocumentRepository,
    DuplicateDocumentError,
    NewChunk,
)
from app.llm.base import EMBEDDING_DIMENSIONS

SHA_A = "a" * 64
SHA_B = "b" * 64


def chunk(text: str, value: float = 0.1) -> NewChunk:
    return NewChunk(text=text, embedding=[value] * EMBEDDING_DIMENSIONS)


def test_new_chunk_rejects_wrong_embedding_dimension() -> None:
    with pytest.raises(ValidationError, match=f"{EMBEDDING_DIMENSIONS} values"):
        NewChunk(text="x", embedding=[0.1] * 3)


@pytest.mark.db
async def test_create_and_read_back_document_with_ordered_chunks(db_session: AsyncSession) -> None:
    repo = DocumentRepository(db_session)

    created = await repo.create_with_chunks(
        name="returns.md",
        sha256=SHA_A,
        chunks=[chunk("Returns within 30 days."), chunk("Refunds…")],
    )
    found = await repo.get_by_sha256(SHA_A)
    chunks = await repo.list_chunks(created.id)

    assert isinstance(created, DocumentOut)  # Pydantic, never an ORM object
    assert found == created
    assert created.chunk_count == 2
    assert [(c.ordinal, c.text) for c in chunks] == [
        (0, "Returns within 30 days."),
        (1, "Refunds…"),
    ]
    assert await repo.get_by_sha256(SHA_B) is None


@pytest.mark.db
async def test_duplicate_sha256_is_refused_and_session_stays_usable(
    db_session: AsyncSession,
) -> None:
    repo = DocumentRepository(db_session)
    await repo.create_with_chunks(name="faq.md", sha256=SHA_A, chunks=[chunk("Q/A")])

    with pytest.raises(DuplicateDocumentError):
        await repo.create_with_chunks(name="faq-copy.md", sha256=SHA_A, chunks=[chunk("Q/A")])

    documents = await repo.list_documents()  # still works after the failed insert
    assert [d.name for d in documents] == ["faq.md"]


@pytest.mark.db
async def test_list_documents_counts_chunks_including_empty_documents(
    db_session: AsyncSession,
) -> None:
    repo = DocumentRepository(db_session)
    await repo.create_with_chunks(name="empty.txt", sha256=SHA_A, chunks=[])
    await repo.create_with_chunks(name="policy.md", sha256=SHA_B, chunks=[chunk("a"), chunk("b")])

    counts = {d.name: d.chunk_count for d in await repo.list_documents()}

    assert counts == {"empty.txt": 0, "policy.md": 2}


@pytest.mark.db
async def test_delete_removes_chunks_by_cascade(db_session: AsyncSession) -> None:
    repo = DocumentRepository(db_session)
    created = await repo.create_with_chunks(name="p.md", sha256=SHA_A, chunks=[chunk("a")])

    assert await repo.delete(created.id) is True
    assert await repo.delete(created.id) is False
    remaining = await db_session.scalar(select(func.count(Chunk.id)))
    assert remaining == 0


@pytest.mark.db
async def test_database_itself_rejects_wrong_dimension(db_session: AsyncSession) -> None:
    # Defence in depth: even code that bypasses NewChunk cannot store a bad vector.
    document = Document(
        name="x", sha256=SHA_A, chunks=[Chunk(ordinal=0, text="x", embedding=[1.0])]
    )

    with pytest.raises(DBAPIError, match="expected 768 dimensions"):
        async with db_session.begin_nested():
            db_session.add(document)
