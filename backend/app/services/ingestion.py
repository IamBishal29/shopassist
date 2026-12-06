"""Ingestion: uploaded file -> text -> chunks -> embeddings -> one database transaction.

Ordered from cheap to expensive: the duplicate check runs before extraction and
embedding, so re-uploading a file costs nothing. Nothing is saved unless every step
succeeds, so there are never half-ingested documents.
"""

import hashlib
import logging
import time
from dataclasses import dataclass
from pathlib import PurePath

from sqlalchemy.ext.asyncio import AsyncSession

from app.db.repositories import DocumentOut, DocumentRepository, DuplicateDocumentError, NewChunk
from app.llm.base import LLMClient
from app.services.chunking import chunk_text
from app.services.extraction import ExtractionError, extract_text

logger = logging.getLogger(__name__)

EMBED_BATCH_SIZE = 50


@dataclass(frozen=True)
class IngestResult:
    document: DocumentOut
    created: bool  # False: the same file was already stored (idempotent re-upload)


class IngestionService:
    def __init__(self, session: AsyncSession, llm: LLMClient, max_chunks: int) -> None:
        self._session = session
        self._repo = DocumentRepository(session)
        self._llm = llm
        self._max_chunks = max_chunks

    async def ingest(self, filename: str, data: bytes) -> IngestResult:
        start = time.perf_counter()
        name = _safe_name(filename)
        sha256 = hashlib.sha256(data).hexdigest()

        existing = await self._repo.get_by_sha256(sha256)
        if existing is not None:
            logger.info("ingest skipped duplicate", extra={"sha256": sha256[:12]})
            return IngestResult(existing, created=False)

        chunks = chunk_text(extract_text(name, data))
        if len(chunks) > self._max_chunks:
            raise ExtractionError(
                f"document is too long ({len(chunks)} chunks, max {self._max_chunks}); "
                "split it into smaller files"
            )

        vectors: list[list[float]] = []
        for i in range(0, len(chunks), EMBED_BATCH_SIZE):
            vectors.extend(await self._llm.embed(chunks[i : i + EMBED_BATCH_SIZE]))

        new_chunks = [NewChunk(text=t, embedding=v) for t, v in zip(chunks, vectors, strict=True)]
        try:
            document = await self._repo.create_with_chunks(
                name=name, sha256=sha256, chunks=new_chunks
            )
            await self._session.commit()
        except DuplicateDocumentError:
            # Lost a race with an identical concurrent upload: theirs is stored, so are we.
            await self._session.rollback()
            winner = await self._repo.get_by_sha256(sha256)
            if winner is None:  # pragma: no cover - would mean it was deleted in between
                raise
            return IngestResult(winner, created=False)

        logger.info(
            "ingest stored document",
            extra={
                "sha256": sha256[:12],
                "chunks": len(chunks),
                "latency_ms": round((time.perf_counter() - start) * 1000, 1),
            },
        )
        return IngestResult(document, created=True)


def _safe_name(filename: str) -> str:
    """Keep only the base name (no client paths like C:\\Users\\...), at most 255 chars."""
    path = PurePath(filename.replace("\\", "/").strip())
    stem, suffix = (path.stem or "untitled"), path.suffix[:16]
    return stem[: 255 - len(suffix)] + suffix  # trim the stem, never the extension
