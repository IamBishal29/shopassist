"""Write the eval report as Markdown (for people) and JSON (for diffing runs)."""

import json
from dataclasses import asdict
from datetime import datetime
from pathlib import Path
from typing import Any

from evals.scoring import MIN_CORRECT, MIN_REFUSALS, CaseResult, Summary, meets_targets


def write_reports(
    results: list[CaseResult], summary: Summary, meta: dict[str, str], out_dir: Path, now: datetime
) -> tuple[Path, Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    stem = now.strftime("%Y%m%d-%H%M%S")
    md_path, json_path = out_dir / f"{stem}.md", out_dir / f"{stem}.json"
    md_path.write_text(markdown(results, summary, meta), encoding="utf-8")
    json_path.write_text(json.dumps(as_json(results, summary, meta), indent=2), encoding="utf-8")
    return md_path, json_path


def markdown(results: list[CaseResult], summary: Summary, meta: dict[str, str]) -> str:
    verdict = "PASS" if meets_targets(summary) else "FAIL"
    lines = [
        f"# ShopAssist eval report: {verdict}",
        "",
        " · ".join(f"{k}: `{v}`" for k, v in meta.items()),
        "",
        "| Metric | Result | Target |",
        "|---|---|---|",
        f"| Correct | {summary.passed}/{summary.total} ({summary.correct_rate:.0%}) "
        f"| ≥ {MIN_CORRECT:.0%} |",
        f"| Correct refusals | {summary.refused_correctly}/{summary.should_refuse} "
        f"({summary.refusal_rate:.0%}) | {MIN_REFUSALS:.0%} |",
        f"| Citations | {summary.citations_ok}/{summary.cited_cases} "
        f"({summary.citation_rate:.0%}) | - |",
        f"| Over-refusals (answerable but refused) | {summary.over_refusals} | 0 |",
        f"| Errors | {summary.errors} | 0 |",
        "",
        "| Case | Category | Expected | Got | Result | Why |",
        "|---|---|---|---|---|---|",
    ]
    for r in results:
        got = r.outcome.kind if r.outcome else "error"
        why = r.error or "; ".join(r.failures) or ""
        lines.append(
            f"| {r.case.id} | {r.case.category} | {r.case.expect.kind} | {got} "
            f"| {'pass' if r.passed else '**FAIL**'} | {_cell(why)} |"
        )
    failed = [r for r in results if not r.passed and r.outcome]
    if failed:
        lines += ["", "## Failed answers", ""]
        for r in failed:
            assert r.outcome is not None
            lines += [
                f"**{r.case.id}**: {_cell(r.case.question)}",
                "",
                f"> {_cell(r.outcome.answer)}",
                "",
            ]
    return "\n".join(lines) + "\n"


def as_json(results: list[CaseResult], summary: Summary, meta: dict[str, str]) -> dict[str, Any]:
    return {
        "meta": meta,
        "summary": asdict(summary)
        | {
            "correct_rate": summary.correct_rate,
            "refusal_rate": summary.refusal_rate,
            "citation_rate": summary.citation_rate,
            "meets_targets": meets_targets(summary),
        },
        "cases": [
            {
                "id": r.case.id,
                "category": r.case.category,
                "passed": r.passed,
                "failures": r.failures,
                "error": r.error,
                "outcome": asdict(r.outcome) if r.outcome else None,
            }
            for r in results
        ],
    }


def _cell(text: str) -> str:
    return " ".join(text.split()).replace("|", "\\|")
