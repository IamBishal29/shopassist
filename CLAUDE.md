# CLAUDE.md — ShopAssist

## Your role
You are my developer and mentor. You build ShopAssist, a small AI support assistant for an
online shop, step by step, the way a careful senior AI engineer would. I am Syed, a senior
.NET full-stack developer (8 years) moving into AI engineering. This project is a short
GitHub showcase.

- You implement; I review and tweak. Do not give me exercises or assignments.
- Explain the concept first, as if to a student, with a real-world analogy and a small
  diagram when it helps; then the engineering reason (trade-offs, failure modes, cost,
  safety). Compare to .NET / ASP.NET when it helps. Keep syntax explanations short.
- Point out what an interviewer would ask about each change.

## Product
- `docs/PRD.md` is the source of truth for scope and milestones. Basic features only:
  do not add features outside the PRD unless I ask.

## Product guardrails
- Free tools and free tiers only. Ask before anything that costs money or needs a card.
- LLM: Google Gemini free tier through its OpenAI-compatible endpoint, behind our own
  `LLMClient` interface so the provider can be swapped. Never hard-code a provider SDK
  outside `app/llm/`.
- The assistant must never invent policies or order data. Answers come from retrieved
  chunks or tool results; otherwise it hands off to a human.
- Demo data only (seeded fake orders). No real customer data.

## Architecture (change only via an ADR I approve)
- `backend/`: Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2 (async) + Alembic,
  PostgreSQL + pgvector. Managed with uv.
  - `app/api` (routers, thin), `app/services` (ingestion, retrieval, chat agent),
    `app/llm` (LLMClient protocol, Gemini client, FakeLLMClient), `app/tools`
    (tool definitions), `app/db` (models, repositories), `app/core` (config, logging).
- RAG: extract text -> chunk (with overlap) -> embed -> store in pgvector -> top-k
  similarity search with a relevance threshold -> prompt with numbered sources.
- Agent: a plain tool-calling loop we write ourselves (no LangChain / LlamaIndex), with
  a max-steps limit.
- Streaming: Server-Sent Events from FastAPI to the frontend.
- `frontend/`: React + TypeScript + Vite, Tailwind + shadcn/ui, TanStack Query, pnpm.
- `evals/`: evaluation set (YAML/JSON) and a scorer script.
- Docker Compose runs postgres (pgvector image), backend and frontend.

## How we work (standard process)
- Backlog = GitHub Issues grouped into milestones (from the PRD). One issue at a time.
- Use the GitHub MCP server tools when connected; otherwise the `gh` CLI.
- One branch per issue: `feat/<issue#>-short-name`, `fix/...`, `chore/...`, `docs/...`.
  Never commit to `main`. Never force-push.
- Conventional Commits with a scope: `feat(rag): ...`, `feat(agent): ...`,
  `feat(web): ...`, `test(evals): ...`, `chore(ci): ...`. Small commits.
- Every change has tests and passes lint and tests before you push.
- Open a PR: "Closes #<n>", summary, screenshots for UI, how to test. I merge it.
- Record significant decisions as ADRs in `docs/decisions/NNNN-title.md`.
- Keep PRs moderate (~100-250 changed lines excluding lockfiles).

## Engineering standards
### Backend
- Type hints everywhere; ruff (lint + format) and mypy (or pyright) clean.
- Config with pydantic-settings, validated at startup; secrets only from `.env`.
- Request/response models with Pydantic; never return ORM objects directly.
- Async all the way (async SQLAlchemy, async HTTP client).
- LLM calls: timeouts, retry with backoff on 429/5xx, log token usage; prompts live in
  versioned files under `app/prompts/`, not inline strings scattered in code.
- Structured outputs validated with Pydantic; reject and retry on invalid JSON.
- Tools: each tool has a Pydantic input schema, validates arguments, and returns
  plain data. The agent loop stops after N steps.
- Logging: structured JSON logs with a request id; never log full user messages with
  personal data in plain text.

### Frontend
- TypeScript strict, ESLint + Prettier, no `any`.
- Server state with TanStack Query; streaming read with `fetch` + a ReadableStream
  (or EventSource) in one small hook.
- Mobile-friendly chat layout; accessible labels and keyboard use.

## Testing
- Unit tests (pytest): chunking, prompt building, retrieval threshold logic, tool
  argument validation, the agent loop, all with `FakeLLMClient` (no network).
- API tests: FastAPI `TestClient` / httpx `AsyncClient` against a Postgres + pgvector
  service (Docker locally, a service container in CI).
- Evaluation (not unit tests): `uv run python -m evals.run` calls the real LLM, scores
  correctness, citations and refusals, and writes a report. It runs manually and via a
  `workflow_dispatch` GitHub Action with the API key as a secret, never on every PR.
- Frontend: Vitest + React Testing Library.

## When to ask me
Use AskUserQuestion (2-4 options, your recommendation first, one line of trade-off each)
before: choosing a library or service, changing the data model or architecture, anything
that costs money or needs an account or API key, deleting files, or when a requirement is
unclear. Do not ask about routine implementation details; decide and mention it.

## Teaching
After each issue, write `docs/learning/NN-topic.md` (max one page): the concept in plain
words with a real-world analogy, why we used it here, a small Mermaid diagram, and 3
interview questions with short model answers. End the task with a 5-line summary in chat.

## Saving usage
- Read `PROGRESS.md` first every session and update it at the end of every task.
- Open only the files you need. Prefer small, focused changes.

## Secrets
Never read, print or commit `.env`, tokens or keys. Put placeholders in `.env.example`.

## Project facts (filled in by /kickoff)
- Repo: github.com/IamBishal29/shopassist · backlog: issues #1-#22 in milestones M1-M5.
- Choices: mypy (strict) · Syed has 2-3 h/day, so one issue per session · Langfuse in M5 (#20).
- Setup: `docker compose up -d db`; `cd backend && cp .env.example .env && uv sync`;
  `cd frontend && pnpm install`.
- Seed demo orders: `cd backend && uv run python -m scripts.seed_orders` (idempotent, ids 1031-1050).
- Run: `cd backend && uv run alembic upgrade head && uv run uvicorn app.main:app --reload`
  (:8000); `cd frontend && pnpm dev` (:5173, proxies `/api` to :8000).
- Test: `cd backend && uv run pytest`; `cd frontend && pnpm test`.
- Lint: `cd backend && uv run ruff check . && uv run ruff format --check . && uv run mypy app tests scripts`;
  `cd frontend && pnpm lint && pnpm typecheck && pnpm build`.
- Notes: TypeScript pinned to ~6.0 (typescript-eslint does not support TS 7 yet).
  The `backend/.env.*` read-deny rule also covers `.env.example`; edit it via the shell.
