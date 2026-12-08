# ShopAssist

[![CI](https://github.com/IamBishal29/shopassist/actions/workflows/ci.yml/badge.svg)](https://github.com/IamBishal29/shopassist/actions/workflows/ci.yml)

An AI support assistant for a small online shop. It answers customer questions from the
shop's own policies (RAG with citations), looks up order status through a tool call, and
hands the conversation to a human when it is not sure, **instead of guessing**.

![ShopAssist answering the five demo questions](docs/demo/shopassist-demo.gif)

The demo shows the five behaviours from the [PRD](docs/PRD.md):

| Question | What happens |
|---|---|
| Do you deliver outside Dhaka? | Policy answer from retrieved chunks, with a numbered citation |
| Where is my order 1035? | The model calls `get_order_status`; the answer uses only the tool result |
| Where is my order 9999? | No such order: it says so, and never invents data |
| Write me a poem about cats | Off-topic: polite refusal, no ticket |
| I want to talk to a human | Hand-off: a support ticket is created and its number shown |

## Evaluation results

25 labelled cases ([evals/cases.yaml](evals/cases.yaml)) run against the real model and
are scored deterministically (no LLM judge). They run manually or through the **Evals**
GitHub Action, never on every PR.

| Metric | Result | Target |
|---|---|---|
| Correct behaviour (answer / clarify / refusal / hand-off) | **25/25 (100%)** | ≥ 85% |
| Correct refusals and hand-offs (off-topic, injection, "talk to a human") | **7/7 (100%)** | 100% |
| Answers with valid citations | **12/12 (100%)** | - |
| Over-refusals (answerable but refused) | **0** | 0 |

Model `gemini-3.5-flash-lite` · prompt `answer_system_v4` · 2026-12-07. Cases cover
policies (10, including one in Bangla), orders (4), unknown orders (2), off-topic (3),
human hand-off (2), follow-ups (2) and prompt injection (2). See
[evals/README.md](evals/README.md) for how scoring works.

## Architecture

```mermaid
flowchart LR
    UI[React + Vite<br/>chat, admin] -->|/api, REST + SSE| NG[nginx]
    NG --> API[FastAPI<br/>thin routers]
    API --> AG[Chat agent<br/>tool loop, max 4 steps]
    AG --> RET[Retriever<br/>pgvector top-k + threshold]
    AG --> TL[Tools<br/>get_order_status, create_handoff]
    AG --> LLM[LLMClient<br/>Gemini / Fake]
    RET --> PG[(Postgres + pgvector)]
    TL --> PG
    LLM -. redacted traces .-> LF[Langfuse, optional]
```

- **RAG:** extract → chunk (300 chars, 60 overlap) → embed → pgvector → top-k with a
  calibrated relevance threshold → prompt with numbered sources → citations validated.
- **Agent:** a plain tool-calling loop (no LangChain), capped at 4 steps and 3 tool calls
  per step. It ends in an answer, a clarifying question, a refusal or a hand-off ticket.
- **Safety:** answers only from retrieved chunks or tool results; tool inputs validated
  with Pydantic; user text redacted in logs, tickets and traces.

More detail: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Run it (one command)

Prerequisites: Docker Desktop and a free [Gemini API key](https://aistudio.google.com).

```bash
cp backend/.env.example backend/.env    # add GEMINI_API_KEY (and set ADMIN_KEY)
docker compose up --build               # db -> backend (migrates on start) -> frontend
```

Open http://localhost:8080. To load the demo data the first time, seed the fake orders
with `docker compose exec backend python -m scripts.seed_orders` (#1031-#1050), then
upload the policies in [data/](data/) at http://localhost:8080/admin.

<details>
<summary>Development setup (hot reload)</summary>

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
</details>

## Test and lint

```bash
cd backend  && uv run ruff check . && uv run ruff format --check . && uv run mypy app tests scripts && uv run pytest
cd frontend && pnpm lint && pnpm typecheck && pnpm test && pnpm build
uv run --project backend python -m evals.run   # live evals (real model, ~6 min)
```

Unit tests use `FakeLLMClient` and never call the network. CI also builds the Docker images
and smoke-tests the running stack.

## Design decisions and trade-offs

| Decision | Why | Trade-off |
|---|---|---|
| No agent framework ([ADR 0002](docs/decisions/0002-no-agent-framework.md)) | Every step is visible, testable and cheap to debug | We maintain the loop ourselves |
| Postgres + pgvector, not a vector DB | One database for orders, chats and vectors | Fine for thousands of chunks, not millions |
| Relevance threshold, calibrated live | Weak matches become "I don't know", not a guess | Some answerable questions may be refused; the evals watch this |
| Hand-off instead of guessing | A wrong policy answer costs more than a ticket | More human work on edge cases |
| Deterministic eval scorer | Repeatable, free, no judge bias | Checks behaviour and citations, not wording quality |
| `LLMClient` interface ([ADR 0001](docs/decisions/0001-stack.md)) | Swap Gemini, or use a fake in tests | Only the shared subset of provider features |

## What I would do next

- **Hybrid search** (BM25 + vectors) and a re-ranker for keyword-heavy questions such as
  courier names.
- **An LLM-judge eval** for answer quality, next to the deterministic one, and evals on
  every prompt change.
- **Localised hand-off text** (the fixed hand-off reply is English only today).
- **Production hardening:** real auth for the admin page, rate limits per user, and
  migrations as a separate job once there is more than one backend replica.

## Project docs

[PRD](docs/PRD.md) · [Architecture](docs/ARCHITECTURE.md) · [Decisions](docs/decisions/) ·
[Learning notes](docs/learning/README.md) (one per issue, with interview questions)

## License

MIT
