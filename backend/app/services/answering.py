"""Grounded answers: retrieve sources -> agent loop with tools -> checked answer.

The model is told to answer only from sources or tool results, but we do not trust it
blindly: citations are validated against the sources actually sent, and an answer that
neither cites a source nor rests on a successful tool result is replaced by the refusal.
"""

import logging
import re
from collections.abc import Sequence
from string import Template
from typing import Literal, Protocol
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from app.db.types import HandoffReason
from app.llm.base import ChatMessage, LLMClient
from app.prompts import load_prompt
from app.services.agent import AgentRun, run_agent
from app.services.retrieval import RetrievedChunk
from app.tools.base import ToolContext, ToolRegistry

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = "answer_system_v4"
USER_PROMPT = "answer_user_v1"
NO_ANSWER = "NO_ANSWER"
ASK_PREFIX = "ASK:"
NO_SOURCES = "(no relevant policy sources found)"
REFUSAL = (
    "Sorry, I couldn't find that in our shop policies. "
    "If you'd like help from a person, just ask to talk to our support team."
)
# Fixed text, never model-written: a hand-off must not promise anything.
HANDOFF_MESSAGE = (
    "I've passed your question to our support team. Your ticket number is #{ticket_id}. "
    "A team member will get back to you soon."
)

_CITATION = re.compile(r"\[(\d+(?:\s*,\s*\d+)*)\]")


class ChunkRetriever(Protocol):
    async def retrieve(self, query: str, k: int | None = None) -> list[RetrievedChunk]: ...


class TicketOpener(Protocol):
    async def open_ticket(
        self, reason: HandoffReason, question: str, conversation_id: UUID | None = None
    ) -> int: ...


class Citation(BaseModel):
    model_config = ConfigDict(frozen=True)

    number: int  # the [n] used in the answer text
    document_id: int
    document_name: str
    chunk_id: int


AnswerKind = Literal["answer", "clarify", "refusal", "handoff"]


class Answer(BaseModel):
    answer: str
    citations: list[Citation]
    refused: bool
    kind: AnswerKind
    tools_used: list[str] = []
    # Why we refused: user_request, max_steps, ungrounded or model_said_no_answer.
    refusal_reason: str | None = None
    ticket_id: int | None = None  # set when the question was handed to a human


def build_messages(
    question: str, sources: list[RetrievedChunk], history: Sequence[ChatMessage] = ()
) -> list[ChatMessage]:
    """System prompt, earlier turns (context only), then sources + the current question."""
    numbered = "\n\n".join(
        f"[{n}] ({chunk.document_name})\n{_neutralise(chunk.text)}"
        for n, chunk in enumerate(sources, start=1)
    )
    # Say so explicitly: an empty block is ambiguous for the model.
    numbered = numbered or NO_SOURCES
    user = Template(load_prompt(USER_PROMPT)).substitute(
        sources=numbered, question=_neutralise(question)
    )
    return [
        ChatMessage(role="system", content=load_prompt(SYSTEM_PROMPT)),
        *(_clean_turn(turn) for turn in history),
        ChatMessage(role="user", content=user),
    ]


def retrieval_query(question: str, history: Sequence[ChatMessage]) -> str:
    """Follow-ups like "and for cards?" match nothing alone: prepend the previous user turn.

    Cheaper than asking the LLM to rewrite the query (no extra call). Used only as a
    fallback (see AnswerService._retrieve), so it never decides whether a question is
    on topic.
    """
    previous = next((m.content for m in reversed(history) if m.role == "user"), "")
    return f"{previous}\n{question}".strip()


def _clean_turn(turn: ChatMessage) -> ChatMessage:
    # Old [n] markers point to sources that are no longer in the prompt: drop them so the
    # model cannot "cite" a stale number. Earlier user text is neutralised like the question.
    if turn.role == "assistant":
        return ChatMessage(role="assistant", content=strip_invalid_citations(turn.content, 0))
    return ChatMessage(role=turn.role, content=_neutralise(turn.content))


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


def decide(run: AgentRun, sources: list[RetrievedChunk]) -> Answer:
    """Turn the agent's final output into what the customer sees (see learning note 10)."""
    tools_used = [o.name for o in run.tool_outcomes]
    if run.stopped == "terminal_tool":  # the model called create_handoff
        return _refusal("user_request", tools_used)
    if run.stopped == "max_steps":
        return _refusal("max_steps", tools_used)
    text = run.final_text
    if not text or NO_ANSWER in text:
        return _refusal("model_said_no_answer", tools_used)
    if text.startswith(ASK_PREFIX):
        question = text.removeprefix(ASK_PREFIX).strip()
        return Answer(
            answer=question, citations=[], refused=False, kind="clarify", tools_used=tools_used
        )

    citations = parse_citations(text, sources)
    tool_grounded = any(o.ok for o in run.tool_outcomes)
    if not citations and not tool_grounded:
        # Neither a real source nor real tool data backs this text: do not show it.
        return _refusal("ungrounded", tools_used)
    return Answer(
        answer=strip_invalid_citations(text, len(sources)),
        citations=citations,
        refused=False,
        kind="answer",
        tools_used=tools_used,
    )


def _refusal(reason: str, tools_used: list[str]) -> Answer:
    return Answer(
        answer=REFUSAL,
        citations=[],
        refused=True,
        kind="refusal",
        tools_used=tools_used,
        refusal_reason=reason,
    )


def handoff_reason(answer: Answer, had_sources: bool) -> HandoffReason | None:
    """Which refusals become a ticket. Plain off-topic chatter does not (no queue spam)."""
    match answer.refusal_reason:
        case "user_request" | "max_steps" | "ungrounded" as reason:
            return reason
        case "model_said_no_answer" if had_sources or answer.tools_used:
            return "no_answer"  # shop-related, but we could not answer it
        case _:
            return None


class AnswerService:
    def __init__(
        self,
        retriever: ChunkRetriever,
        llm: LLMClient,
        registry: ToolRegistry,
        ctx: ToolContext,
        tickets: TicketOpener,
        *,
        max_steps: int,
        max_calls_per_step: int,
    ) -> None:
        self._retriever = retriever
        self._llm = llm
        self._registry = registry
        self._ctx = ctx
        self._tickets = tickets
        self._max_steps = max_steps
        self._max_calls_per_step = max_calls_per_step

    async def answer(
        self,
        question: str,
        *,
        history: Sequence[ChatMessage] = (),
        conversation_id: UUID | None = None,
    ) -> Answer:
        # Empty retrieval is not a refusal any more: order questions need no documents,
        # they need the tool. Off-topic questions cost one model call that says NO_ANSWER.
        sources, on_topic = await self._retrieve(question, history)
        run = await run_agent(
            self._llm,
            self._registry,
            self._ctx,
            build_messages(question, sources, history),
            max_steps=self._max_steps,
            max_calls_per_step=self._max_calls_per_step,
        )
        result = decide(run, sources)
        reason = handoff_reason(result, had_sources=on_topic)
        if reason is not None:
            result = await self._hand_off(result, reason, question, conversation_id)
        logger.info(
            "answer",
            extra={
                "kind": result.kind,
                "reason": result.refusal_reason,
                "sources": len(sources),
                "on_topic": on_topic,
                "citations": len(result.citations),
                "tools": result.tools_used,
                "steps": run.steps,
                "ticket_id": result.ticket_id,
                "history": len(history),
            },
        )
        return result

    async def _retrieve(
        self, question: str, history: Sequence[ChatMessage]
    ) -> tuple[list[RetrievedChunk], bool]:
        """Sources for the prompt, and whether the question itself is about the shop.

        The question alone decides "on topic": sources borrowed from the previous turn
        must not turn "do you sell laptops?" into a ticket (#39). The combined query is
        only a fallback, so a follow-up like "and for cards?" still finds its policy.
        """
        sources = await self._retriever.retrieve(question)
        if sources or not any(m.role == "user" for m in history):
            return sources, bool(sources)
        return await self._retriever.retrieve(retrieval_query(question, history)), False

    async def _hand_off(
        self,
        refusal: Answer,
        reason: HandoffReason,
        question: str,
        conversation_id: UUID | None,
    ) -> Answer:
        try:
            ticket_id = await self._tickets.open_ticket(reason, question, conversation_id)
        except Exception:
            # Safe fallback: the customer still gets the refusal, never an error page.
            logger.exception("hand-off ticket failed", extra={"reason": reason})
            return refusal
        return refusal.model_copy(
            update={
                "answer": HANDOFF_MESSAGE.format(ticket_id=ticket_id),
                "kind": "handoff",
                "ticket_id": ticket_id,
            }
        )
