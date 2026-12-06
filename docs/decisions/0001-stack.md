# 0001: Technology stack

- Status: Accepted
- Date: 2026-12-06

## Context

ShopAssist is a ~2-week showcase of practical AI engineering (RAG, tool calling,
guardrails, evals). It must run on free tiers, be easy to clone and run with one command,
and look like a production-shaped service rather than a notebook.

## Decision

- **Backend**: Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2 (async), Alembic; managed with uv.
- **Vector store**: PostgreSQL + pgvector (same database as orders, chats and tickets).
- **LLM**: Google Gemini free tier via its OpenAI-compatible endpoint, behind our own
  `LLMClient` protocol.
- **Frontend**: React + TypeScript + Vite, Tailwind + shadcn/ui, TanStack Query; pnpm.
- **Quality**: ruff, mypy (strict), pytest; ESLint, Prettier, Vitest.
- **Tracing (M5)**: Langfuse free cloud tier, wired in behind the `LLMClient` boundary.

## Alternatives considered

| Option | Why not (here) |
| --- | --- |
| **LangChain / LlamaIndex** | Hides the RAG and tool loop we want to show and understand; fast-moving APIs; heavy dependency tree. See ADR 0002. |
| **Chroma** (or another dedicated vector DB) | One more service to run; no transactions with relational data (orders, tickets). pgvector gives SQL joins, backups and one connection string. Chroma is simpler for a notebook, not for a service. |
| **Streamlit** UI | Very fast to build, but it looks like a prototype, cannot show a real SSE client, and does not demonstrate a frontend/backend split. React + Vite shows production shape. |
| OpenAI / Anthropic APIs | Paid. Gemini free tier is enough, and the `LLMClient` protocol keeps them swappable. |

## Consequences

- + One database to operate; retrieval can filter with plain SQL.
- + Provider lock-in limited to `app/llm/`.
- − We write more code ourselves (chunking, loop, retries) and must test it.
- − pgvector at this scale uses exact search; an HNSW index can be added later if needed.
