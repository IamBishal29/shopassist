"""Run the eval set against the real model: `uv run --project backend python -m evals.run`.

Everything runs in one database transaction that is rolled back at the end, so an eval run
leaves no conversations or tickets behind (ChatService commits become savepoints).
Calls are paced for the Gemini free tier (15 requests/min); 429s are retried by the client.
"""

import argparse
import asyncio
import io
import logging
import sys
import time
from collections.abc import Awaitable, Callable
from datetime import UTC, date, datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.db.seed import seed_orders
from app.db.session import create_engine
from app.llm.base import LLMClient
from app.llm.factory import get_llm_client
from app.llm.gemini import GeminiClient
from app.services.answering import SYSTEM_PROMPT, AnswerService
from app.services.chat import ChatService
from app.services.handoff import HandoffService
from app.services.ingestion import IngestionService
from app.services.retrieval import Retriever
from app.tools import ToolContext, default_registry
from evals import ROOT
from evals.report import write_reports
from evals.scoring import Case, CaseResult, Outcome, load_cases, meets_targets, score, summarise

CASES = ROOT / "evals" / "cases.yaml"
POLICIES = ROOT / "data" / "sample-policies"
REPORTS = ROOT / "evals" / "reports"

Sleep = Callable[[float], Awaitable[None]]


async def prepare(session: AsyncSession, llm: LLMClient, settings: Settings) -> None:
    """Make sure the sample policies and demo orders exist (both idempotent)."""
    ingestion = IngestionService(session, llm, max_chunks=settings.max_chunks_per_document)
    for path in sorted(POLICIES.glob("*.md")):
        await ingestion.ingest(path.name, path.read_bytes())
    await seed_orders(session, date.today())


def chat_service(session: AsyncSession, llm: LLMClient, settings: Settings) -> ChatService:
    answers = AnswerService(
        Retriever(
            session, llm, top_k=settings.retrieval_top_k, min_score=settings.retrieval_min_score
        ),
        llm,
        default_registry(),
        ToolContext(session=session),
        HandoffService(session),
        max_steps=settings.agent_max_steps,
        max_calls_per_step=settings.agent_max_tool_calls_per_step,
    )
    return ChatService(
        session,
        answers,
        max_messages=settings.chat_history_max_messages,
        max_chars=settings.chat_history_max_chars,
    )


async def run_case(chat: ChatService, case: Case, pace: float, sleep: Sleep) -> CaseResult:
    try:
        conversation_id = None
        for turn in case.history:  # earlier turns build real history; not scored
            conversation_id = (await chat.reply(conversation_id, turn)).conversation_id
            await sleep(pace)
        reply = await chat.reply(conversation_id, case.question)
    except Exception as exc:  # one broken case must not stop the run
        return CaseResult(case, None, [], error=f"{type(exc).__name__}: {exc}")
    outcome = Outcome(
        kind=reply.kind,
        answer=reply.answer,
        cited_documents=[c.document_name for c in reply.citations],
        ticket_id=reply.ticket_id,
        tools_used=reply.tools_used,
    )
    return score(case, outcome)


async def run_cases(
    session: AsyncSession,
    llm: LLMClient,
    settings: Settings,
    cases: list[Case],
    *,
    pace: float,
    sleep: Sleep = asyncio.sleep,
) -> list[CaseResult]:
    await prepare(session, llm, settings)
    chat = chat_service(session, llm, settings)
    results = []
    for n, case in enumerate(cases, start=1):
        result = await run_case(chat, case, pace, sleep)
        print(f"[{n:2}/{len(cases)}] {'pass' if result.passed else 'FAIL'}  {case.id}")
        results.append(result)
        await sleep(pace)
    return results


async def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--only", help="run only cases whose id contains this text")
    parser.add_argument("--pace", type=float, default=6.0, help="seconds between model turns")
    args = parser.parse_args(argv)

    logging.basicConfig(level=logging.WARNING)  # keep the console readable
    if isinstance(sys.stdout, io.TextIOWrapper):
        sys.stdout.reconfigure(encoding="utf-8")  # Windows consoles default to cp1252
    settings = get_settings()
    cases = [c for c in load_cases(CASES) if not args.only or args.only in c.id]
    llm = get_llm_client(settings)
    engine = create_engine(settings.database_url)
    started = time.perf_counter()
    try:
        async with engine.connect() as conn:
            outer = await conn.begin()
            session = AsyncSession(
                bind=conn, join_transaction_mode="create_savepoint", expire_on_commit=False
            )
            try:
                results = await run_cases(session, llm, settings, cases, pace=args.pace)
            finally:
                await session.close()
                await outer.rollback()  # an eval run leaves no trace in the database
    finally:
        await engine.dispose()
        if isinstance(llm, GeminiClient):
            await llm.aclose()

    summary = summarise(results)
    meta = {
        "model": settings.gemini_chat_model,
        "prompt": SYSTEM_PROMPT,
        "cases": str(len(cases)),
        "duration_s": f"{time.perf_counter() - started:.0f}",
    }
    md_path, _ = write_reports(results, summary, meta, REPORTS, datetime.now(UTC))
    print(
        f"\ncorrect {summary.passed}/{summary.total} ({summary.correct_rate:.0%}) · "
        f"refusals {summary.refused_correctly}/{summary.should_refuse} · "
        f"citations {summary.citations_ok}/{summary.cited_cases} · report: {md_path}"
    )
    return 0 if meets_targets(summary) else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
