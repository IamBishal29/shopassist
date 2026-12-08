# ShopAssist architecture

As of 2026-12-06. Scope lives in [PRD.md](PRD.md); decisions live in [decisions/](decisions/).

## 1. Components

```mermaid
flowchart LR
    subgraph Browser
        UI[React + Vite<br/>chat page, admin page]
    end
    subgraph Backend["FastAPI backend (Python 3.12)"]
        API[app/api<br/>thin routers, SSE]
        SVC[app/services<br/>ingestion, retrieval, chat agent]
        TOOLS[app/tools<br/>get_order_status, create_handoff]
        LLM[app/llm<br/>LLMClient protocol<br/>GeminiClient, FakeLLMClient]
        DB[app/db<br/>SQLAlchemy models, repositories]
        PROMPTS[app/prompts<br/>versioned prompt files]
    end
    PG[(PostgreSQL + pgvector<br/>documents, chunks, orders,<br/>conversations, tickets)]
    GEM[Gemini API<br/>OpenAI-compatible endpoint]
    LF[Langfuse, optional<br/>redacted traces]

    UI -- REST + SSE --> API
    API --> SVC
    SVC --> TOOLS
    SVC --> LLM
    SVC --> DB
    SVC --> PROMPTS
    TOOLS --> DB
    DB --> PG
    LLM -- HTTPS --> GEM
    LLM -. traces .-> LF
```

Rules that keep it swappable and testable:

- Routers only parse requests and call a service. Business logic lives in `app/services`.
- Only `app/llm` knows about Gemini. Everything else depends on the `LLMClient` protocol,
  so tests inject `FakeLLMClient` and never touch the network.
- Repositories return Pydantic/plain data to services; APIs never return ORM objects.

## 2. RAG ingestion pipeline

```mermaid
flowchart LR
    U[Admin uploads<br/>PDF / TXT / MD] --> H{SHA-256 of file<br/>already stored?}
    H -- yes --> S[Skip: no duplicates]
    H -- no --> X[Extract text]
    X --> C[Chunk<br/>~300 chars, ~60 overlap]
    C --> E[Embed chunks<br/>LLMClient.embed]
    E --> P[(pgvector<br/>chunks.embedding)]
```

- **Content hash** makes re-upload idempotent (PRD feature 1).
- **Overlap** keeps a sentence that straddles two chunks findable from either side.
- Embedding dimension is fixed in the migration; changing the embedding model means a
  re-embed job and a new migration.

## 3. Answer flow with tools and hand-off

```mermaid
sequenceDiagram
    participant C as Customer
    participant API as FastAPI (SSE)
    participant A as Chat agent
    participant R as Retriever
    participant L as LLMClient
    participant T as Tools
    C->>API: POST /chat {session_id, message}
    API->>A: run(session, message)
    A->>R: top-k similar chunks
    R-->>A: chunks with score >= threshold (maybe none)
    loop at most N steps
        A->>L: system prompt + history + numbered sources + tool schemas
        alt model asks for a tool
            L-->>A: tool_call get_order_status(order_id)
            A->>T: validate args (Pydantic), run
            T-->>A: plain data (or "not found")
        else model answers
            L-->>A: answer text with [1], [2] citations
        end
    end
    alt no relevant chunks and no tool result, or user asks for a human
        A->>T: create_handoff(reason)
        A-->>API: "I'll connect you with a human" + ticket id
    else grounded answer
        A-->>API: stream tokens + citations
    end
    API-->>C: SSE events: token, citation, done
```

Guardrails, in order of defence:

1. **Retrieval threshold**: below the score threshold, a chunk is not a source.
2. **Prompt contract**: answer only from numbered sources or tool results, else hand off.
3. **Max steps**: the tool loop stops after N iterations, so a confused model cannot loop.
4. **Validated tool args**: a bad `order_id` is rejected before it reaches the database.
5. **Evals**: refusal cases in the eval set must be 100% correct (PRD success criteria).

## 4. Runtime and delivery

```mermaid
flowchart LR
    Dev[Feature branch] --> PR[Pull request]
    PR --> CI[GitHub Actions CI<br/>ruff, mypy, pytest + pgvector service<br/>eslint, tsc, vitest, build<br/>Docker images + stack smoke test]
    CI --> Merge[Syed merges to main]
    Manual[workflow_dispatch] --> Evals[Evals job<br/>real Gemini, GEMINI_API_KEY secret]
    Compose[docker compose up] --> Svc[db -> backend -> frontend<br/>gated by healthchecks]
```

Containers (see [learning note 21](learning/21-containers-and-multi-stage-builds.md)):

- **frontend**: nginx (non-root, :8080) serves the built SPA and proxies `/api/*` to the
  backend with the prefix stripped, the same contract as the Vite dev proxy. Proxy
  buffering is off so SSE tokens stream.
- **backend**: uv-built virtualenv on `python:3.12-slim`, non-root. It runs
  `alembic upgrade head`, then `exec uvicorn`. It reports healthy only after migrating.
  Secrets come from `backend/.env` at runtime and are never baked into the image.
- **db**: `pgvector/pgvector:pg17` with a named volume.
- **Tracing** (optional): `TracingLLMClient` wraps the LLM client when the `LANGFUSE_*` keys
  are set, and sends one trace per HTTP request (trace id = request id) with redacted text only.
