# Progress

## Current
- Milestone: M1 Foundation (last issue)
- Issue: #4 Gemini client + llm-check (PR #27 open)
- Branch: feat/4-gemini-client
- Next step: Syed adds GEMINI_API_KEY to backend/.env, runs `uv run python -m app.llm.check`, then merges PR #27. Then `/next-task` starts M2 with #5 (documents + chunks tables; ADR 0003 on embedding dimension, which needs the dimension printed by llm-check).

## Done
- Idea and scope agreed: ShopAssist (docs/PRD.md)
- Stack agreed: FastAPI + Postgres/pgvector + Gemini free tier + React
- Agent kit added (CLAUDE.md, skills, settings)
- Kickoff choices: mypy, 2-3 h/day, Langfuse in M5
- Docs: ARCHITECTURE.md, ADR 0001-0002, learning note 00
- Backlog: labels, milestones M1-M5, issues #1-#22
- Kickoff PRs #23 and #24 merged
- #2 (PR #25 merged): async engine/session, migration 0001 (pgvector), /health/ready, DB tests (REQUIRE_DB in CI)
- #4: GeminiClient (OpenAI-compatible, httpx), retry/backoff+jitter, factory, load_prompt, llm-check (PR #27)
- #3 (PR #26 merged): stdlib JSON logging, request-id ASGI middleware, redact() for PII (PR #26)
- Scaffold: backend (FastAPI /health, settings, LLMClient + FakeLLMClient, Alembic), frontend
  (Vite React TS, Tailwind, shadcn/ui, TanStack Query, Vitest), compose (pgvector), CI + evals
  workflows, PR template

## Decisions waiting for Syed
- Delete GETTING-STARTED.md and setup-tools.ps1? (kickoff did not delete them without asking)
- Get a free Gemini API key (aistudio.google.com) and put it in backend/.env (needed for #4)
- Add the GEMINI_API_KEY repository secret before running the Evals workflow (#19)

## Log
- 2026-12-06: PRD and agent kit created
- 2026-12-06: kickoff done; scaffold + docs PRs opened and merged
- 2026-12-06: #2 implemented, PR #25 opened and merged
- 2026-12-06: #3 implemented, PR #26 opened and merged (no Claude attribution in commits/PRs from now on)
- 2026-12-06: #4 implemented, PR #27 opened; live llm-check pending the API key
