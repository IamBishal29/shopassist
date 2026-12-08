# ShopAssist

An AI support assistant for a small online shop. It answers customer questions from the
shop's own policies (RAG with citations), looks up order status through a tool call, and
hands the conversation to a human when it is not sure, instead of guessing.

> Status: M1 Foundation in progress. Demo GIF and evaluation results arrive in M5.

## Stack

FastAPI · Pydantic v2 · SQLAlchemy 2 (async) · PostgreSQL + pgvector · Google Gemini
(free tier, OpenAI-compatible endpoint) · React + TypeScript + Vite · Tailwind + shadcn/ui ·
TanStack Query · GitHub Actions.

No agent framework: the RAG pipeline and tool-calling loop are written by hand
([ADR 0002](docs/decisions/0002-no-agent-framework.md)).

## Architecture

```mermaid
flowchart LR
    UI[React chat + admin] -- REST + SSE --> API[FastAPI]
    API --> AG[Chat agent<br/>tool loop, max steps]
    AG --> RET[Retriever<br/>pgvector top-k + threshold]
    AG --> TL[Tools<br/>get_order_status, hand-off]
    AG --> LLM[LLMClient<br/>Gemini / Fake]
    RET --> PG[(Postgres + pgvector)]
    TL --> PG
```

More detail in [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) and the [PRD](docs/PRD.md).

## Run with Docker (whole app)

Prerequisite: Docker Desktop.

```bash
cp backend/.env.example backend/.env    # then add your free Gemini key (and ADMIN_KEY)
docker compose up --build               # db -> backend (migrates on start) -> frontend
docker compose exec backend python -m scripts.seed_orders   # demo orders #1031-#1050
```

Open http://localhost:8080 (chat) and http://localhost:8080/admin (upload the policies in
`data/`). The images are multi-stage and run as non-root. Secrets are read from
`backend/.env` at runtime and are never copied into an image. Without a key the app still
starts, and the chat endpoints answer 503.

## Run locally (development)

Prerequisites: [uv](https://docs.astral.sh/uv/), Node.js LTS + pnpm, Docker Desktop.

```bash
docker compose up -d db                 # Postgres + pgvector on :5432

cd backend
cp .env.example .env                    # then add your free Gemini key
uv sync
uv run alembic upgrade head
uv run python -m scripts.seed_orders   # 20 fake demo orders (#1031-#1050)
uv run uvicorn app.main:app --reload    # http://localhost:8000/health

cd ../frontend
pnpm install
pnpm dev                                # http://localhost:5173
```

## Test and lint

```bash
cd backend  && uv run ruff check . && uv run ruff format --check . && uv run mypy app tests && uv run pytest
cd frontend && pnpm lint && pnpm typecheck && pnpm test && pnpm build
```

Unit tests use `FakeLLMClient` and never call the network. Evaluations against the real
model run manually (`uv run python -m evals.run` or the **Evals** GitHub Action).

## Project docs

- [PRD](docs/PRD.md) · [Architecture](docs/ARCHITECTURE.md) · [Decisions](docs/decisions/) ·
  [Learning notes](docs/learning/)

## License

MIT
