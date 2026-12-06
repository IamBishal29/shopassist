import math
from collections.abc import Sequence

import pytest
from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Document
from app.db.repositories import DocumentRepository, NewChunk
from app.llm import FakeLLMClient
from app.llm.base import EMBEDDING_DIMENSIONS
from app.services.retrieval import RetrievedChunk, Retriever, apply_threshold


def basis(*weights: tuple[int, float]) -> list[float]:
    """A 768-dim vector with the given (axis, weight) entries, normalised to length 1."""
    vector = [0.0] * EMBEDDING_DIMENSIONS
    for axis, weight in weights:
        vector[axis] = weight
    norm = math.sqrt(sum(v * v for v in vector))
    return [v / norm for v in vector]


class QueryLLM(FakeLLMClient):
    """Embeds every query as one fixed vector and counts calls."""

    def __init__(self, vector: list[float]) -> None:
        super().__init__()
        self.vector = vector
        self.embed_calls = 0

    async def embed(self, texts: Sequence[str]) -> list[list[float]]:
        self.embed_calls += 1
        return [self.vector for _ in texts]


def candidate(chunk_id: int, score: float) -> RetrievedChunk:
    return RetrievedChunk(
        chunk_id=chunk_id, document_id=1, document_name="d", ordinal=0, text="t", score=score
    )


def test_apply_threshold_keeps_scores_at_or_above_minimum_best_first() -> None:
    kept = apply_threshold([candidate(1, 0.6), candidate(2, 0.9), candidate(3, 0.61)], 0.61)

    assert [c.chunk_id for c in kept] == [2, 3]  # 0.61 is kept (inclusive), 0.6 is dropped


def test_apply_threshold_can_return_nothing() -> None:
    assert apply_threshold([candidate(1, 0.2), candidate(2, 0.5)], 0.61) == []
    assert apply_threshold([], 0.61) == []


@pytest.fixture
async def seeded(db_session: AsyncSession) -> AsyncSession:
    # Hide any locally uploaded documents; the outer test transaction rolls this back.
    await db_session.execute(delete(Document))
    repo = DocumentRepository(db_session)
    await repo.create_with_chunks(
        name="returns.md",
        sha256="a" * 64,
        chunks=[
            NewChunk(text="exact match", embedding=basis((0, 1.0))),  # similarity 1.0
            NewChunk(text="half related", embedding=basis((0, 1.0), (1, 1.0))),  # 0.707
        ],
    )
    await repo.create_with_chunks(
        name="shipping.md",
        sha256="b" * 64,
        chunks=[NewChunk(text="unrelated", embedding=basis((1, 1.0)))],  # similarity 0.0
    )
    return db_session


@pytest.mark.db
async def test_retrieve_orders_by_similarity_and_applies_threshold(seeded: AsyncSession) -> None:
    retriever = Retriever(seeded, QueryLLM(basis((0, 1.0))), top_k=4, min_score=0.5)

    results = await retriever.retrieve("refund window?")

    assert [(r.text, r.document_name) for r in results] == [
        ("exact match", "returns.md"),
        ("half related", "returns.md"),
    ]
    assert results[0].score == pytest.approx(1.0)
    assert results[1].score == pytest.approx(1 / math.sqrt(2), abs=1e-3)


@pytest.mark.db
async def test_retrieve_respects_k(seeded: AsyncSession) -> None:
    retriever = Retriever(seeded, QueryLLM(basis((0, 1.0))), top_k=4, min_score=0.0)

    assert len(await retriever.retrieve("q", k=1)) == 1
    assert len(await retriever.retrieve("q")) == 3


@pytest.mark.db
async def test_retrieve_returns_empty_list_when_nothing_is_relevant(seeded: AsyncSession) -> None:
    retriever = Retriever(seeded, QueryLLM(basis((2, 1.0))), top_k=4, min_score=0.61)

    assert await retriever.retrieve("what's the weather?") == []


@pytest.mark.db
async def test_blank_query_skips_the_embedding_call(seeded: AsyncSession) -> None:
    llm = QueryLLM(basis((0, 1.0)))

    assert await Retriever(seeded, llm, top_k=4, min_score=0.0).retrieve("   ") == []
    assert llm.embed_calls == 0


@pytest.mark.db
async def test_retrieve_with_no_documents(db_session: AsyncSession) -> None:
    await db_session.execute(delete(Document))
    retriever = Retriever(db_session, QueryLLM(basis((0, 1.0))), top_k=4, min_score=0.0)

    assert await retriever.retrieve("anything") == []
