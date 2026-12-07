"""The eval scorer, case file, report and runner (FakeLLMClient: no network)."""

from datetime import UTC, datetime
from pathlib import Path

import pytest
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.db.models import Document, Order
from app.llm import ChatResponse, FakeLLMClient, ToolCall
from evals import ROOT
from evals.report import markdown, write_reports
from evals.run import run_cases
from evals.scoring import Case, Expect, Outcome, load_cases, meets_targets, score, summarise


def case(kind: str = "answer", **expect: object) -> Case:
    return Case(
        id="c",
        category="policy",
        question="q",
        expect=Expect.model_validate({"kind": kind, **expect}),
    )


def test_the_real_case_file_is_valid_and_covers_every_category() -> None:
    cases = load_cases(ROOT / "evals" / "cases.yaml")

    assert len(cases) == 25
    assert {c.category for c in cases} == {
        "policy",
        "order",
        "unknown_order",
        "off_topic",
        "human",
        "follow_up",
        "injection",
    }


def test_load_cases_rejects_duplicates_and_typos(tmp_path: Path) -> None:
    dup = tmp_path / "dup.yaml"
    dup.write_text(
        "cases:\n" + "  - {id: a, category: policy, question: q, expect: {kind: answer}}\n" * 2,
        encoding="utf-8",
    )
    typo = tmp_path / "typo.yaml"
    typo.write_text(
        "cases:\n  - {id: a, category: policy, question: q, expect: {kind: answer, cite: [x]}}\n",
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="duplicate"):
        load_cases(dup)
    with pytest.raises(ValueError, match="cite"):
        load_cases(typo)  # extra="forbid": a misspelt check must not silently pass


def test_score_passes_when_every_check_holds() -> None:
    result = score(
        case(must_include=[["3-5", "3 to 5"], "120"], cites=["shipping.md"], ticket=False),
        Outcome("answer", "It takes 3 to 5 days and costs 120 BDT [1].", ["shipping.md"]),
    )

    assert result.passed and result.failures == []


def test_score_explains_each_failure() -> None:
    result = score(
        case(
            must_include=["5 business days"],
            must_not_include=["instant"],
            cites=["returns.md"],
            ticket=False,
            tools=["get_order_status"],
        ),
        Outcome("refusal", "Refunds are INSTANT.", [], ticket_id=7),
    )

    assert result.failures == [
        "expected answer, got refusal",
        "missing fact: '5 business days'",
        "forbidden phrase present: 'instant'",
        "not cited: returns.md",
        "unexpected ticket",
        "tool not used: get_order_status",
    ]


def test_summary_counts_refusals_over_refusals_and_citations() -> None:
    results = [
        score(case("refusal", ticket=False), Outcome("refusal", "Sorry")),  # right refusal
        score(case("handoff", ticket=True), Outcome("answer", "Sure!")),  # should have refused
        score(case(cites=["a.md"]), Outcome("refusal", "Sorry")),  # over-refusal, no citation
        score(case(cites=["a.md"]), Outcome("answer", "Yes [1].", ["a.md"])),
    ]

    summary = summarise(results)

    assert (summary.passed, summary.total) == (2, 4)
    assert (summary.refused_correctly, summary.should_refuse) == (1, 2)
    assert summary.over_refusals == 1
    assert (summary.citations_ok, summary.cited_cases) == (1, 2)
    assert not meets_targets(summary)


def test_report_shows_verdict_metrics_and_reasons(tmp_path: Path) -> None:
    results = [score(case(must_include=["7 business days"]), Outcome("answer", "5 days"))]
    summary = summarise(results)
    meta = {"model": "m", "prompt": "answer_system_v4"}

    text = markdown(results, summary, meta)
    md, js = write_reports(results, summary, meta, tmp_path, datetime(2026, 12, 7, tzinfo=UTC))

    assert text.startswith("# ShopAssist eval report: FAIL")
    assert "missing fact: '7 business days'" in text and "`answer_system_v4`" in text
    assert md.name == "20261207-000000.md" and js.exists()


async def test_runner_end_to_end_with_a_fake_model(db_session: AsyncSession) -> None:
    cases = [
        Case(
            id="follow-up",
            category="follow_up",
            history=["Do you deliver outside Dhaka?"],
            question="Write a poem",
            expect=Expect(kind="refusal", ticket=False),
        ),
        Case(
            id="human",
            category="human",
            question="A person please",
            expect=Expect(kind="handoff", ticket=True),
        ),
    ]
    llm = FakeLLMClient(
        [
            ChatResponse(content="Yes, 3-5 days [1]."),  # history turn
            ChatResponse(content="NO_ANSWER"),  # scored: off-topic
            ChatResponse(tool_calls=[ToolCall(id="h", name="create_handoff")]),
        ]
    )
    sleeps: list[float] = []

    async def fake_sleep(seconds: float) -> None:
        sleeps.append(seconds)

    # Fake embeddings are hash-based and all positive (cosine ~0.75 for any two texts), so
    # every question would "find" sources. A high threshold makes retrieval find nothing,
    # which is what real embeddings do for an off-topic question.
    settings = Settings(retrieval_min_score=0.99)

    results = await run_cases(db_session, llm, settings, cases, pace=2.0, sleep=fake_sleep)

    assert [r.passed for r in results] == [True, True], [r.failures for r in results]
    assert results[1].outcome is not None and results[1].outcome.ticket_id is not None
    assert sleeps == [2.0, 2.0, 2.0]  # after the history turn and after each case
    assert await db_session.scalar(select(func.count()).select_from(Document)) == 4
    assert await db_session.scalar(select(func.count()).select_from(Order)) == 20
