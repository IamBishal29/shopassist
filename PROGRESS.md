# Progress

## Current
- Milestone: M2 Knowledge and RAG
- Issue: #8 retriever: top-k cosine + relevance threshold (not started, paused)
- Branch: feat/8-retriever (only this progress note so far)
- Next step: PAUSED by Syed until GEMINI_API_KEY is in backend/.env. Then: run `uv run python -m app.llm.check` (expect dimensions=768 (ok)), and `/next-task` resumes #8: build the retriever and calibrate the threshold on real embeddings within #8.

## Done
- Idea and scope agreed: ShopAssist (docs/PRD.md)
- Stack agreed: FastAPI + Postgres/pgvector + Gemini free tier + React
- Agent kit added (CLAUDE.md, skills, settings)
- Kickoff choices: mypy, 2-3 h/day, Langfuse in M5
- Docs: ARCHITECTURE.md, ADR 0001-0002, learning note 00
- Backlog: labels, milestones M1-M5, issues #1-#22
- Kickoff PRs #23 and #24 merged
- #2 (PR #25 merged): async engine/session, migration 0001 (pgvector), /health/ready, DB tests (REQUIRE_DB in CI)
- #7 (PR #30 merged): IngestionService (hash-first, batched embed, one transaction), POST/GET /admin/documents with X-Admin-Key, prod admin-key guard, python-multipart (PR #30)
- #6 (PR #29 merged): pypdf extraction (PDF/TXT/MD, fails loudly), chunk_text 800/150 on paragraph+sentence boundaries (PR #29)
- #5 (PR #28 merged): ADR 0003 (gemini-embedding-001, 768 dims as code constant), migration 0002 documents/chunks, DocumentRepository, alembic check in CI (PR #28)
- #4 (PR #27 merged): GeminiClient (OpenAI-compatible, httpx), retry/backoff+jitter, factory, load_prompt, llm-check (PR #27)
- #3 (PR #26 merged): stdlib JSON logging, request-id ASGI middleware, redact() for PII (PR #26)
- Scaffold: backend (FastAPI /health, settings, LLMClient + FakeLLMClient, Alembic), frontend
  (Vite React TS, Tailwind, shadcn/ui, TanStack Query, Vitest), compose (pgvector), CI + evals
  workflows, PR template

## Decisions waiting for Syed
- Delete GETTING-STARTED.md and setup-tools.ps1? (kickoff did not delete them without asking)
- Get a free Gemini API key and put it in backend/.env, then run `uv run python -m app.llm.check` (must print dimensions=768 (ok)); still not done, needed before #7 ingests real files
- Add the GEMINI_API_KEY repository secret before running the Evals workflow (#19)

## Log
- 2026-12-06: PRD and agent kit created
- 2026-12-06: kickoff done; scaffold + docs PRs opened and merged
- 2026-12-06: #2 implemented, PR #25 opened and merged
- 2026-12-06: #3 implemented, PR #26 opened and merged (no Claude attribution in commits/PRs from now on)
- 2026-12-06: #4 implemented, PR #27 opened and merged; live llm-check pending the API key
- 2026-12-06: #5 implemented (768 dims chosen), PR #28 opened and merged
- 2026-12-06: #6 implemented, PR #29 opened and merged
- 2026-12-06: #7 implemented, PR #30 opened and merged
- 2026-12-06: #8 paused before starting: waiting for the Gemini API key (Syed chose to calibrate the threshold with real embeddings inside #8)
