# Evals

25 labelled cases (`cases.yaml`) run against the **real** model and scored deterministically
(kind, key facts, forbidden phrases, cited documents, ticket, tools). Manual only: real cost,
free-tier rate limits (15 requests/min) and non-deterministic output.

```bash
docker compose up -d db                      # from the repo root
cd backend && uv run alembic upgrade head && cd ..
uv run --project backend python -m evals.run            # ~6 min, writes evals/reports/<time>.md/.json
uv run --project backend python -m evals.run --only order   # a subset by case id
```

- Ingests `data/sample-policies/` and seeds demo orders itself (idempotent), and runs inside
  one rolled-back transaction, so it leaves **no** chats or tickets behind.
- Exit code 1 when below target: correct >= 85% and correct refusals = 100%.
- GitHub: Actions → **Evals** → Run workflow (needs the `GEMINI_API_KEY` repository secret);
  the report is uploaded as the `eval-report` artifact.
- Adding a case: copy one in `cases.yaml`, keep facts short and taken from the source data,
  and add one for every real failure you find. Do not edit a case just to make it pass.
