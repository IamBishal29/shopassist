"""Retrieval: embed the question, take the k nearest chunks, drop the irrelevant ones.

Top-k alone always returns k results, even for "what's the weather?". The similarity
threshold turns "nothing relevant" into an empty list, which the answer step turns into
an honest refusal or hand-off instead of a confident answer built from unrelated text.
"""

import logging
from collections.abc import Sequence

from pydantic import BaseModel, ConfigDict
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Chunk, Document
from app.llm.base import LLMClient

logger = logging.getLogger(__name__)


class RetrievedChunk(BaseModel):
    model_config = ConfigDict(frozen=True)

    chunk_id: int
    document_id: int
    document_name: str  # for citations
    ordinal: int
    text: str
    score: float  # cosine similarity: 1 = same meaning, ~0 = unrelated


def apply_threshold(candidates: Sequence[RetrievedChunk], min_score: float) -> list[RetrievedChunk]:
    """Keep candidates scoring at least `min_score`, best first."""
    kept = [c for c in candidates if c.score >= min_score]
    return sorted(kept, key=lambda c: c.score, reverse=True)


class Retriever:
    def __init__(self, session: AsyncSession, llm: LLMClient, top_k: int, min_score: float) -> None:
        self._session = session
        self._llm = llm
        self._top_k = top_k
        self._min_score = min_score

    async def retrieve(self, query: str, k: int | None = None) -> list[RetrievedChunk]:
        if not query.strip():
            return []  # nothing to search for; do not spend an embedding call
        (vector,) = await self._llm.embed([query])
        distance = Chunk.embedding.cosine_distance(vector)  # pgvector <=> operator
        statement = (
            select(Chunk, Document.name, distance.label("distance"))
            .join(Document, Document.id == Chunk.document_id)
            .order_by(distance)
            .limit(k or self._top_k)
        )
        rows = (await self._session.execute(statement)).all()
        candidates = [
            RetrievedChunk(
                chunk_id=chunk.id,
                document_id=chunk.document_id,
                document_name=name,
                ordinal=chunk.ordinal,
                text=chunk.text,
                score=round(1.0 - float(dist), 4),
            )
            for chunk, name, dist in rows
        ]
        kept = apply_threshold(candidates, self._min_score)
        logger.info(
            "retrieval",
            extra={
                "candidates": len(candidates),
                "kept": len(kept),
                "top_score": candidates[0].score if candidates else None,
                "min_score": self._min_score,
            },
        )
        return kept
