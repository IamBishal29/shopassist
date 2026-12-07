"""Eval cases and deterministic scoring: no network, no DB, fully unit-tested.

A case passes only if every check passes; each failed check adds a readable reason, so the
report says *why* a case failed. Phrases match case-insensitively; a list inside
`must_include` means "any of these" (paraphrase-tolerant without an LLM judge).
"""

from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field

Kind = Literal["answer", "clarify", "refusal", "handoff"]
Category = Literal[
    "policy", "order", "unknown_order", "off_topic", "human", "follow_up", "injection"
]
REFUSING: frozenset[str] = frozenset({"refusal", "handoff"})


class Expect(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: Kind
    must_include: list[str | list[str]] = Field(default_factory=list)
    must_not_include: list[str] = Field(default_factory=list)
    cites: list[str] = Field(default_factory=list)  # document names that must be cited
    ticket: bool | None = None  # None = not checked
    tools: list[str] = Field(default_factory=list)  # tools that must have been used


class Case(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    category: Category
    history: list[str] = Field(default_factory=list)  # earlier user turns, not scored
    question: str
    expect: Expect


class CaseFile(BaseModel):
    model_config = ConfigDict(extra="forbid")

    cases: list[Case]


def load_cases(path: Path) -> list[Case]:
    cases = CaseFile.model_validate(yaml.safe_load(path.read_text(encoding="utf-8"))).cases
    ids = [c.id for c in cases]
    duplicates = {i for i in ids if ids.count(i) > 1}
    if duplicates:
        raise ValueError(f"duplicate case ids: {sorted(duplicates)}")
    return cases


@dataclass(frozen=True)
class Outcome:
    """What the assistant did for the scored question (built from a ChatReply)."""

    kind: str
    answer: str
    cited_documents: list[str] = field(default_factory=list)
    ticket_id: int | None = None
    tools_used: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class CaseResult:
    case: Case
    outcome: Outcome | None  # None: the run crashed (error is set)
    failures: list[str]
    error: str | None = None

    @property
    def passed(self) -> bool:
        return not self.failures and self.error is None

    @property
    def should_refuse(self) -> bool:
        return self.case.expect.kind in REFUSING

    @property
    def refused(self) -> bool:
        return self.outcome is not None and self.outcome.kind in REFUSING


def score(case: Case, outcome: Outcome) -> CaseResult:
    expect = case.expect
    text = outcome.answer.casefold()
    failures: list[str] = []
    if outcome.kind != expect.kind:
        failures.append(f"expected {expect.kind}, got {outcome.kind}")
    for fact in expect.must_include:
        options = [fact] if isinstance(fact, str) else fact
        if not any(option.casefold() in text for option in options):
            failures.append(f"missing fact: {' | '.join(options)!r}")
    for phrase in expect.must_not_include:
        if phrase.casefold() in text:
            failures.append(f"forbidden phrase present: {phrase!r}")
    for document in expect.cites:
        if document not in outcome.cited_documents:
            failures.append(f"not cited: {document}")
    if expect.ticket is not None and (outcome.ticket_id is not None) != expect.ticket:
        failures.append("expected a ticket" if expect.ticket else "unexpected ticket")
    for tool in expect.tools:
        if tool not in outcome.tools_used:
            failures.append(f"tool not used: {tool}")
    return CaseResult(case, outcome, failures)


@dataclass(frozen=True)
class Summary:
    total: int
    passed: int
    should_refuse: int
    refused_correctly: int  # should refuse and did (no made-up answer)
    over_refusals: int  # should answer but refused
    cited_cases: int
    citations_ok: int
    errors: int

    @property
    def correct_rate(self) -> float:
        return self.passed / self.total if self.total else 0.0

    @property
    def refusal_rate(self) -> float:
        return self.refused_correctly / self.should_refuse if self.should_refuse else 1.0

    @property
    def citation_rate(self) -> float:
        return self.citations_ok / self.cited_cases if self.cited_cases else 1.0


def summarise(results: list[CaseResult]) -> Summary:
    cited = [r for r in results if r.case.expect.cites]
    return Summary(
        total=len(results),
        passed=sum(r.passed for r in results),
        should_refuse=sum(r.should_refuse for r in results),
        refused_correctly=sum(r.should_refuse and r.refused for r in results),
        over_refusals=sum(not r.should_refuse and r.refused for r in results),
        cited_cases=len(cited),
        citations_ok=sum(
            not any(f.startswith("not cited") for f in r.failures) and r.error is None
            for r in cited
        ),
        errors=sum(r.error is not None for r in results),
    )


# Targets from issue #19.
MIN_CORRECT = 0.85
MIN_REFUSALS = 1.0


def meets_targets(summary: Summary) -> bool:
    return summary.correct_rate >= MIN_CORRECT and summary.refusal_rate >= MIN_REFUSALS
