"""Grounded answers: retrieved chunks -> prompt with numbered sources -> checked answer.

The model is told to answer only from the sources and cite them, but we do not trust it
blindly: citations are validated against the sources actually sent, and an answer with no
valid citation is treated as ungrounded and replaced by the refusal.
"""

import logging
import re
from string import Template
from typing import Protocol

from pydantic import BaseModel, ConfigDict

from app.llm.base import ChatMessage, LLMClient
from app.prompts import load_prompt
from app.services.retrieval import RetrievedChunk

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = "answer_system_v1"
USER_PROMPT = "answer_user_v1"
NO_ANSWER = "NO_ANSWER"
REFUSAL = (
    "Sorry, I couldn't find that in our shop policies. "
    "I can connect you with a member of our support team."
)

_CITATION = re.compile(r"\[(\d+(?:\s*,\s*\d+)*)\]")


class ChunkRetriever(Protocol):
    async def retrieve(self, query: str, k: int | None = None) -> list[RetrievedChunk]: ...


class Citation(BaseModel):
    model_config = ConfigDict(frozen=True)

    number: int  # the [n] used in the answer text
    document_id: int
    document_name: str
    chunk_id: int


class Answer(BaseModel):
    answer: str
    citations: list[Citation]
    refused: bool


def build_messages(question: str, sources: list[RetrievedChunk]) -> list[ChatMessage]:
    numbered = "\n\n".join(
        f"[{n}] ({chunk.document_name})\n{_neutralise(chunk.text)}"
        for n, chunk in enumerate(sources, start=1)
    )
    user = Template(load_prompt(USER_PROMPT)).substitute(
        sources=numbered, question=_neutralise(question)
    )
    return [
        ChatMessage(role="system", content=load_prompt(SYSTEM_PROMPT)),
        ChatMessage(role="user", content=user),
    ]


def _neutralise(text: str) -> str:
    """Stop quoted text from closing or opening our <sources> block (prompt injection)."""
    return re.sub(r"</?\s*sources\s*>", "[sources tag removed]", text, flags=re.IGNORECASE)


def parse_citations(answer: str, sources: list[RetrievedChunk]) -> list[Citation]:
    """Citations in order of first use; numbers that match no source are dropped."""
    seen: dict[int, Citation] = {}
    for group in _CITATION.findall(answer):
        for raw in group.split(","):
            number = int(raw)
            if 1 <= number <= len(sources) and number not in seen:
                chunk = sources[number - 1]
                seen[number] = Citation(
                    number=number,
                    document_id=chunk.document_id,
                    document_name=chunk.document_name,
                    chunk_id=chunk.chunk_id,
                )
    return list(seen.values())


def strip_invalid_citations(answer: str, source_count: int) -> str:
    """Remove [n] markers that point to no source, so text and citation list agree."""

    def keep_valid(match: re.Match[str]) -> str:
        numbers = [n.strip() for n in match.group(1).split(",")]
        valid = [n for n in numbers if 1 <= int(n) <= source_count]
        return f"[{', '.join(valid)}]" if valid else ""

    cleaned = _CITATION.sub(keep_valid, answer)
    # Removing a marker can leave "5 days ." or double spaces behind; tidy them.
    cleaned = re.sub(r"[ \t]+([.,!?;:])", r"\1", cleaned)
    return re.sub(r"[ \t]{2,}", " ", cleaned).strip()


class AnswerService:
    def __init__(self, retriever: ChunkRetriever, llm: LLMClient) -> None:
        self._retriever = retriever
        self._llm = llm

    async def answer(self, question: str) -> Answer:
        sources = await self._retriever.retrieve(question)
        if not sources:
            return self._refuse("no_relevant_sources", sources=0)

        response = await self._llm.chat(build_messages(question, sources))
        text = response.content.strip()
        if not text or NO_ANSWER in text:
            return self._refuse("model_said_no_answer", sources=len(sources))

        citations = parse_citations(text, sources)
        if not citations:
            # An answer that cites nothing it was given is not grounded: do not show it.
            return self._refuse("no_valid_citation", sources=len(sources))

        text = strip_invalid_citations(text, len(sources))
        logger.info(
            "answer",
            extra={"refused": False, "sources": len(sources), "citations": len(citations)},
        )
        return Answer(answer=text, citations=citations, refused=False)

    @staticmethod
    def _refuse(reason: str, sources: int) -> Answer:
        logger.info("answer", extra={"refused": True, "reason": reason, "sources": sources})
        return Answer(answer=REFUSAL, citations=[], refused=True)
