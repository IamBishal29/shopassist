# 00: How we work

**Analogy:** a restaurant kitchen. The backlog is the order rail (tickets), a branch is your
own station, a pull request is plating the dish for the head chef to taste, CI is the
food-safety checklist that runs on every plate, and an ADR is the note in the recipe book
saying *why* we use this oven.

## The loop for every issue

```mermaid
flowchart LR
    I[GitHub issue] --> B[branch feat/12-chunking]
    B --> C[small commits<br/>feat(rag): ...]
    C --> P[push + PR<br/>Closes #12]
    P --> CI{CI green?}
    CI -- no --> C
    CI -- yes --> R[Syed reviews + merges]
    R --> M[main]
```

- **Issues and milestones**: one issue = one small, testable outcome; a milestone groups
  them (M1..M5 from the PRD). Like work items in an Azure DevOps sprint.
- **Branches**: `feat/<n>-name`, `fix/...`, `chore/...`, `docs/...`. Never commit to
  `main`, never force-push; `main` only changes through a merged PR.
- **Conventional Commits**: `type(scope): summary`, e.g. `feat(agent): add max-steps limit`.
  Readable history, and changelogs can be generated from it.
- **PRs**: ~100-250 changed lines, "Closes #n" (GitHub closes the issue on merge),
  how to test, screenshots for UI.
- **CI** (GitHub Actions): on every PR, the backend job runs ruff (lint + format), mypy and
  pytest against a real Postgres + pgvector service container; the frontend job runs
  ESLint, `tsc`, Vitest and a build. Red CI = no merge.
- **Evals** are not CI: they call the real LLM (cost, rate limits, non-determinism), so they
  run manually via `workflow_dispatch` with the API key stored as a repository secret.
- **ADRs** (`docs/decisions/NNNN-title.md`): context, decision, alternatives, consequences.
  Short, immutable; a later ADR supersedes an earlier one rather than editing it.
- **uv** is our Python toolchain: like `dotnet` + NuGet in one. `pyproject.toml` ≈ `.csproj`,
  `uv.lock` ≈ `packages.lock.json`, `uv sync` ≈ `dotnet restore`, `uv run X` runs X inside
  the project's virtual environment (installing Python 3.12 if needed).
- **pnpm** does the same for the frontend; `--frozen-lockfile` in CI fails if the lockfile
  is out of date, so builds are reproducible.

## Interview questions

1. **Why keep PRs small?** Reviewers catch more bugs in 200 lines than in 2,000; CI failures
   are easier to pin down; rollbacks are cheap.
2. **Why not run LLM evals on every PR?** They are slow, cost tokens, hit rate limits and are
   non-deterministic. Unit tests use a fake LLM for determinism; evals run on demand and
   track quality over time.
3. **What is an ADR and when do you write one?** A short record of a significant,
   hard-to-reverse decision with its alternatives, so future engineers know *why*, not just
   *what*. Write one when changing architecture, data model or a core dependency.
