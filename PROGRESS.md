# Progress

## Current
- Milestone: M5 Quality and polish (last issue)
- Issue: #22 showcase README (PR #47 open)
- Branch: docs/22-showcase-readme
- Next step: Syed merges PR #47. That completes the backlog (#1-#22, M1-M5). Then: decide the open items under "Decisions waiting for Syed"; optional follow-ups only if Syed asks (README "What I would do next": hybrid search + re-ranker, LLM-judge eval, localised hand-off text, admin auth/rate limits). Demo GIF tooling (not in repo): scratchpad record.mjs (CDP screencast) + make_gif.py (`uv run --no-project --with pillow`), merges frames with <400 changed px. If `git switch` is blocked by Syed's local backend/.env.example edit: `git stash push -- backend/.env.example`, switch/pull, `git stash pop` (never read the file). Tests pass Langfuse keys = None explicitly because Settings() reads backend/.env.

## Done
- #22: showcase README (demo GIF of the 5 PRD questions, eval table, current architecture, trade-offs, next steps), learning notes index, ARCHITECTURE runtime section, docs link test (PR #47)
- #21: multi-stage images (backend uv + slim, non-root, migrate then exec uvicorn; frontend pnpm build + nginx-unprivileged with /api proxy, SSE unbuffered, SPA fallback), compose with healthchecks/depends_on, .env only at runtime, CI docker smoke job; nginx (routine) (PR #46)
- #20: TracingLLMClient decorator (redacted, truncated text; no tool args or embed text; error type only; fail-safe), trace id = request id, on only with both LANGFUSE_* keys; official langfuse SDK + Langfuse Cloud Hobby (decided) (PR #45)
- #19: evals/cases.yaml (25 cases, 7 categories), deterministic scorer (decided), runner in a rolled-back transaction, MD+JSON reports with model/prompt, exit 1 below target, Evals workflow with Postgres; PyYAML dev dep (decided); Settings loads backend/.env by absolute path; live 25/25 (PR #44)
- #18: GET /admin/tickets + /admin/conversations (keyset cursor, decided; limit 1..100; no N+1; aliased preview subquery), useInfiniteQuery + PagedSection, tickets → chats → docs layout, 375px checked (PR #43)
- #17: /admin page (no router library, decided), key in sessionStorage (401 clears it), useQuery list + useMutation upload with invalidation, 4xx no retry, client-side 5 MB check, honest pending state, mobile layout fixed after screenshot review (PR #42)
- #39: on_topic from the question alone; combined (previous turn + question) query only as fallback and never on-topic; per-query fake retriever in tests; live 5/5 (PR #41)
- #16: chat page (ChatPage/MessageBubble/Composer), live region + aria-busy, focus kept in input, IME-safe Enter, hand-off icon+label+ticket, chips grouped by document, 375px checked, screenshots in docs/screenshots; found bug #39 (PR #40)
- #15: hand-written SSE parser (chunk/CRLF/UTF-8 splits), typed streamChat with runtime event guards, useChatStream (useReducer, ref guard, abort + unmount, conversation reuse), 18 Vitest tests; live through Vite proxy OK (PR #38)
- #14: POST /chat/stream (FastAPI EventSourceResponse), verify-then-stream (decided), events token/citation/handoff/done/error, turn stored before streaming, blank check in ChatRequest; live OK (PR #37)
- #13: conversations/messages (UUID ids, redacted user text, ordered by id), tickets.conversation_id, POST /chat, window last 6 msgs / 4000 chars, prompt v4 (history = context only, re-fetch orders), retrieval query adds previous user turn; live 5/5 (PR #36)
- Idea and scope agreed: ShopAssist (docs/PRD.md)
- Stack agreed: FastAPI + Postgres/pgvector + Gemini free tier + React
- Agent kit added (CLAUDE.md, skills, settings)
- Kickoff choices: mypy, 2-3 h/day, Langfuse in M5
- Docs: ARCHITECTURE.md, ADR 0001-0002, learning note 00
- Backlog: labels, milestones M1-M5, issues #1-#22
- Kickoff PRs #23 and #24 merged
- #2 (PR #25 merged): async engine/session, migration 0001 (pgvector), /health/ready, DB tests (REQUIRE_DB in CI)
- #12: handoff_tickets (redacted question), create_handoff terminal tool, triggers user_request/max_steps/ungrounded/no_answer (off-topic: no ticket), fixed reply with ticket id, prompt v3; live 8/8 (PR #35)
- #11 (PR #34 merged): run_agent loop (max 4 steps, 3 calls/step), AnswerService via agent + prompt v2 + decide() (answer/clarify/refusal), fixes: Gemini thought_signature round-trip, retryDelay from 429 body; live 25/25 (PR #34)
- #10 (PR #33 merged): orders table (no PII, approved), seed 1031-1050 (scripts.seed_orders), ToolRegistry + get_order_status (allow-listed output, never raises) (PR #33)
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
- Langfuse keys (optional): free Hobby project at cloud.langfuse.com → backend/.env (#20)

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
- 2026-12-06: #10 implemented, PR #33 opened and merged; local DB seeded with demo orders
- 2026-12-07: #11 implemented, PR #34 opened and merged; hit the free-tier 15/min limit during live eval
- 2026-12-07: #12 implemented, PR #35 opened
- 2026-12-07: #12 PR #35 merged; #13 implemented, PR #36 opened
- 2026-12-07: #13 PR #36 merged; #14 implemented, PR #37 opened
- 2026-12-07: #14 PR #37 merged; #15 implemented, PR #38 opened
- 2026-12-07: #15 PR #38 merged; #16 implemented, PR #40 opened; bug #39 filed
- 2026-12-07: #16 PR #40 merged; #39 fixed, PR #41 opened
- 2026-12-07: #39 PR #41 merged; #17 implemented, PR #42 opened
- 2026-12-07: #17 PR #42 merged; #18 implemented, PR #43 opened
- 2026-12-07: #18 PR #43 merged; #19 implemented, PR #44 opened; first live eval 25/25
- 2026-12-08: #19 PR #44 merged; #20 implemented, PR #45 opened
- 2026-12-08: #20 PR #45 merged; #21 implemented, PR #46 opened
- 2026-12-08: #21 PR #46 merged; #22 implemented, PR #47 opened (last backlog issue)
