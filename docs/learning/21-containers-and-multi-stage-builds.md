# 21 · Containers, multi-stage builds and healthchecks

## The concept
A **container image** is the app plus everything it needs, sealed so it runs the same on
a laptop, in CI and on a server. A **multi-stage build** builds in one image and ships
from another. The build stage has the tools (uv, Node, pnpm, caches). The final stage gets
only the result (the `.venv` + code, or `dist/` + nginx). A **healthcheck** is a command
the container runs to say "I can do my job", not just "my process exists". Compose uses
it with `depends_on: condition: service_healthy` to start services in order.

**Analogy:** a restaurant kitchen versus the plate. You cook with knives, pans and
scraps, but you only send the finished plate to the table. And the waiter (compose)
doesn't seat guests until the kitchen says "ready".

## Why we used it here
- **One command, the right order:** db healthy → backend migrates, then serves
  `/health` → frontend. The backend only reports healthy *after* `alembic upgrade head`.
- **Small and safe images:** the backend image has no uv or build tools. The frontend
  image has no Node at all (82 MB). Both run as **non-root**. `.dockerignore` keeps
  `.env` out, and secrets arrive at runtime through `env_file`.
- **Same contract in dev and prod:** nginx strips `/api` like the Vite proxy, so the
  frontend code doesn't change. `proxy_buffering off` keeps SSE tokens streaming.
- **PID 1:** the entrypoint uses `exec uvicorn`, so uvicorn gets SIGTERM and shuts down
  cleanly (closes DB pools, flushes traces).
- **CI smoke test:** builds the images, waits for health, then checks the proxy, the SPA
  fallback, the migration head, non-root users and that there is no `.env` in the image.

```mermaid
flowchart LR
  B[Browser :8080] --> N[frontend: nginx<br/>dist/ + /api proxy]
  N -->|/api/* minus prefix| A[backend: uvicorn<br/>migrate then serve]
  A --> D[(db: Postgres + pgvector)]
  D -. healthy .-> A -. healthy .-> N
```

## Interview questions
1. **How do you run migrations in containers safely?** For one instance, migrate in the
   entrypoint before the app serves traffic, and only report healthy afterwards. With
   several replicas, run migrations as a separate one-off job (a Kubernetes Job / init
   step) so replicas don't race. Keep migrations backward-compatible (expand, then
   contract) so old and new versions can run side by side during a rollout.
2. **Why multi-stage builds?** Smaller images (faster pulls, cheaper storage), fewer
   tools for an attacker to abuse (no compilers or package managers), and better layer
   caching (dependencies before source code). It's like `dotnet publish` output in an
   `aspnet` runtime image instead of the `sdk` image.
3. **Liveness vs readiness: which do you use for a healthcheck?** Liveness (`/health`)
   must not depend on the DB, or a DB blip restarts healthy apps. Readiness
   (`/health/ready`) says "send me traffic". Compose has a single healthcheck, so we use
   liveness and rely on `depends_on` for the DB.
