---
name: kickoff
description: One-time project kickoff for ShopAssist - confirm open choices, write the architecture, scaffold backend and frontend with CI, and create the GitHub backlog.
---

1. Read CLAUDE.md, PROGRESS.md and docs/PRD.md. Scope and stack are decided; do not
   re-ask them.
2. Ask me with AskUserQuestion, at most 4 questions in total, only about open choices,
   e.g.: mypy vs pyright, how many hours a day I have (to size issues), whether to add
   Langfuse tracing in M5.
3. Write `docs/ARCHITECTURE.md` with Mermaid diagrams (components, the RAG ingestion
   pipeline, the answer flow with tool calls and hand-off) and
   `docs/decisions/0001-stack.md` (alternatives: LangChain, Chroma, Streamlit) and
   `0002-no-agent-framework.md`.
4. Scaffold, in a `chore/kickoff-scaffold` branch:
   - `backend/` with uv (`pyproject.toml`, Python 3.12), FastAPI app with `/health`,
     pydantic-settings config, ruff + mypy config, pytest with one passing test,
     Alembic initialised, `LLMClient` protocol + `FakeLLMClient`.
   - `frontend/` with Vite React TypeScript, ESLint + Prettier, Tailwind + shadcn/ui,
     Vitest with one passing test.
   - `docker-compose.yml` with `pgvector/pgvector` Postgres.
   - `.env.example` (GEMINI_API_KEY, DATABASE_URL, ADMIN_KEY placeholders), `README.md`.
   - `.github/workflows/ci.yml`: on pull_request and push to main; backend job (uv sync,
     ruff check, ruff format --check, mypy, pytest with a pgvector service container)
     and frontend job (pnpm install --frozen-lockfile, lint, typecheck, test, build).
   - `.github/workflows/evals.yml`: workflow_dispatch only, uses the GEMINI_API_KEY
     secret.
   - `.github/pull_request_template.md`.
5. Draft the milestones from the PRD (M1-M5), 3-6 small issues each (goal, acceptance
   criteria, "concepts you'll learn", "interview angle"). Show me the list; after I
   approve, create labels, milestones and issues.
6. Write `docs/learning/00-how-we-work.md` (git flow, PRs, CI, ADRs, uv, in plain words).
7. Fill "Project facts" in CLAUDE.md and update PROGRESS.md.
8. Commit, push, open the PR(s), and give me the links.
