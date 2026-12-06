# 01: Async database sessions, migrations and health probes

**Analogy:** a taxi rank. Opening a Postgres connection is like calling a taxi from across
town: slow. A **connection pool** keeps a few taxis waiting; each request borrows one
(a **session**), makes its trips (queries) and gives it back. **Async** is a waiter who
takes the next table's order while the kitchen cooks, instead of standing at the pass.

```mermaid
flowchart LR
    R1[request] --> D[get_session<br/>Depends]
    R2[request] --> D
    D --> P[(pool: 5 + 5 overflow<br/>pre-ping, recycle 30 min)]
    P --> PG[(Postgres + pgvector)]
    K[orchestrator] -- /health --> L[liveness: process up?]
    K -- /health/ready --> Y[readiness: SELECT 1 within 2 s?]
```

## Why we did it this way

- **Engine per process, session per request.** The engine (pool) is built in the FastAPI
  lifespan and disposed at shutdown; `get_session` yields a session and always closes it.
  .NET equivalent: `AddDbContextPool` + a scoped `DbContext`. Importing the app never
  touches the DB, so tests can swap `app.state.engine`.
- **Async all the way.** FastAPI runs on one event loop; a blocking driver would freeze
  *every* request while one waits on Postgres. `asyncpg` + `AsyncSession` yield instead.
- **`pool_pre_ping`** checks a connection before handing it out, so a DB restart costs one
  reconnect, not a failed customer request.
- **Liveness vs readiness.** `/health` never checks dependencies: restarting the app does
  not fix a DB outage, and a restart storm makes it worse. `/health/ready` returns 503 so
  the load balancer stops routing to this instance until the DB answers. The timeout keeps
  the probe from hanging; the response hides error details (they go to logs).
- **Migrations** (Alembic ≈ EF Core migrations) are versioned, reviewed and reversible.
  `0001` enables `vector`, so later tables can declare `vector(N)` columns.
- **Tests that cannot lie.** DB tests skip locally if Postgres is down, but CI sets
  `REQUIRE_DB=1`, turning a skip into a failure.

## Interview questions

1. **Liveness vs readiness?** Liveness: "is the process alive? if not, restart it."
   Readiness: "can it serve traffic now? if not, take it out of rotation." Dependency
   checks belong in readiness only, or a DB blip triggers restarts across the fleet.
2. **Why async DB access in FastAPI?** One event loop serves all requests; I/O waits must
   yield. Sync drivers either block the loop or need a thread pool, which caps throughput.
3. **How do migrations run in CI/CD?** As an explicit step before the app (or tests)
   start: `alembic upgrade head`, run once per deploy (a job or init container), not by
   every replica at boot; migrations are backward compatible so old and new code can run
   side by side during a rollout.
