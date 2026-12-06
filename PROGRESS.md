# Progress

## Current
- Milestone: M3 Agent and chat
- Issue: #10 tool framework + get_order_status (PR #33 open)
- Branch: feat/10-order-tool
- Next step: Syed merges PR #33; then `/next-task` picks #11 (tool-calling loop with max steps). Live finding for #11: without the grounding prompt the model invents policies, so the loop must use answer rules + retrieved sources + tools together. Note for #12: order questions score ~0.55 (< 0.61), so empty retrieval alone must not trigger hand-off.

## Done
- Idea and scope agreed: ShopAssist (docs/PRD.md)
- Stack agreed: FastAPI + Postgres/pgvector + Gemini free tier + React
- Agent kit added (CLAUDE.md, skills, settings)
- Kickoff choices: mypy, 2-3 h/day, Langfuse in M5
- Docs: ARCHITECTURE.md, ADR 0001-0002, learning note 00
- Backlog: labels, milestones M1-M5, issues #1-#22
- Kickoff PRs #23 and #24 merged
- #2 (PR #25 merged): async engine/session, migration 0001 (pgvector), /health/ready, DB tests (REQUIRE_DB in CI)
- #10: orders table (no PII, approved), seed 1031-1050 (scripts.seed_orders), ToolRegistry + get_order_status (allow-listed output, never raises) (PR #33)
- #9 (PR #32 merged): AnswerService + POST /ask (validated citations, refusal paths, injection hygiene), prompt answer_system_v1 with balanced few-shot; live 20/20 on labelled questions; db_session starts with empty tables (PR #32)
- #8 (PR #31 merged): Retriever (pgvector cosine top-k, threshold 0.61), chunks now 300/60 (calibrated live), sample policies in data/, calibration script; fix: default chat model gemini-3.5-flash-lite, embeddings without index (PR #31)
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
- backend/.env.example shows as modified locally (Syed edited it). Check it holds no real key; never commit it with a key. Kickoff did not stage it.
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
- 2026-12-06: #8 paused, then resumed once the Gemini key was added; llm-check passes live; PR #31 opened and merged
- 2026-12-06: #9 implemented, PR #32 opened and merged; local DB holds the 4 sample policies
- 2026-12-06: #10 implemented, PR #33 opened; local DB seeded with demo orders
