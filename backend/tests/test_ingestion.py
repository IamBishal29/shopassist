from collections.abc import Sequence

import pytest
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Chunk
from app.llm import FakeLLMClient
from app.llm.errors import LLMHTTPError
from app.services.extraction import ExtractionError
from app.services.ingestion import EMBED_BATCH_SIZE, IngestionService, _safe_name

POLICY = b"# Returns\n\nReturn within 30 days.\n\n# Shipping\n\nDhaka: 1-2 days."


class CountingLLM(FakeLLMClient):
    def __init__(self, fail: bool = False) -> None:
        super().__init__()
        self.embed_batches: list[int] = []
        self.fail = fail

    async def embed(self, texts: Sequence[str]) -> list[list[float]]:
        self.embed_batches.append(len(texts))
        if self.fail:
            raise LLMHTTPError(503, "provider down")
        return await super().embed(texts)


async def chunk_rows(session: AsyncSession) -> int:
    return await session.scalar(select(func.count(Chunk.id))) or 0


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("C:\\Users\\jane\\Desktop\\returns.md", "returns.md"),
        ("../../etc/passwd.txt", "passwd.txt"),
        ("", "untitled"),
        ("a" * 300 + ".pdf", "a" * 251 + ".pdf"),
    ],
)
def test_safe_name_strips_paths_and_keeps_extension(raw: str, expected: str) -> None:
    assert _safe_name(raw) == expected


@pytest.mark.db
async def test_ingest_stores_document_and_reupload_is_free(db_session: AsyncSession) -> None:
    llm = CountingLLM()
    service = IngestionService(db_session, llm, max_chunks=200)

    first = await service.ingest("policy.md", POLICY)
    second = await service.ingest("policy-copy.md", POLICY)

    assert first.created and not second.created
    assert second.document.id == first.document.id
    assert first.document.chunk_count == await chunk_rows(db_session) > 0
    assert len(llm.embed_batches) == 1  # the duplicate never reached the embedding API


@pytest.mark.db
async def test_embeds_in_batches(db_session: AsyncSession) -> None:
    llm = CountingLLM()
    text = "\n\n".join(f"Paragraph {i}. " + "Policy text here. " * 40 for i in range(70))

    result = await IngestionService(db_session, llm, max_chunks=500).ingest(
        "big.txt", text.encode()
    )

    assert result.document.chunk_count > EMBED_BATCH_SIZE
    assert max(llm.embed_batches) <= EMBED_BATCH_SIZE
    assert sum(llm.embed_batches) == result.document.chunk_count


@pytest.mark.db
async def test_rejects_documents_over_the_chunk_limit(db_session: AsyncSession) -> None:
    llm = CountingLLM()
    text = "\n\n".join("Policy text here. " * 40 for _ in range(10))

    with pytest.raises(ExtractionError, match="too long"):
        await IngestionService(db_session, llm, max_chunks=3).ingest("long.txt", text.encode())

    assert llm.embed_batches == []  # rejected before spending quota


@pytest.mark.db
async def test_llm_failure_saves_nothing(db_session: AsyncSession) -> None:
    service = IngestionService(db_session, CountingLLM(fail=True), max_chunks=200)

    with pytest.raises(LLMHTTPError):
        await service.ingest("policy.md", POLICY)

    assert await chunk_rows(db_session) == 0
