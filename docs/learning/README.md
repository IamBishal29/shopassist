# Learning notes

One short note per backlog issue. Each one has the concept in plain words with an analogy,
why ShopAssist uses it, a diagram, and three interview questions with model answers.

## Foundation
- [00: How we work](00-how-we-work.md)
- [01: Async database sessions, migrations and health probes](01-async-db-and-health-probes.md)
- [02: Structured logging, request ids and PII hygiene](02-structured-logging-and-request-ids.md)
- [03: An LLM client behind an interface, with timeouts and retries](03-llm-client-retries-and-backoff.md)

## RAG: from documents to grounded answers
- [04: Storing documents and embeddings in Postgres](04-vectors-in-postgres-and-repositories.md)
- [05: Text extraction and chunking with overlap](05-extraction-and-chunking.md)
- [06: Idempotent ingestion behind an admin API](06-idempotent-ingestion-and-admin-api.md)
- [07: Retrieval with top-k and a calibrated relevance threshold](07-retrieval-and-relevance-threshold.md)
- [08: Grounded answers, citations and refusals](08-grounded-answers-and-citations.md)

## Agent and chat
- [09: Tools: typed function calling and least privilege](09-tools-and-least-privilege.md)
- [10: The tool-calling agent loop](10-agent-loop.md)
- [11: Hand-off tickets and guardrail triggers](11-handoff-and-guardrails.md)
- [12: Chat sessions, history windows and token budgets](12-chat-sessions-and-context-windows.md)
- [13: Streaming answers with Server-Sent Events](13-sse-streaming.md)
- [16: Context helps you find; it must not decide relevance](16-context-vs-relevance.md)

## Frontend
- [14: Reading a stream in the browser (fetch, ReadableStream, AbortController)](14-browser-streams-and-abort.md)
- [15: An accessible chat UI that earns trust](15-accessible-chat-ui.md)
- [17: Server state with TanStack Query, and where an admin key lives](17-server-state-and-admin-keys.md)
- [18: Pagination (offset vs. cursor) and protecting admin endpoints](18-pagination-and-admin-endpoints.md)

## Quality and shipping
- [19: Evaluating an LLM app](19-evaluating-an-llm-app.md)
- [20: Tracing LLM calls (observability, traces and spans, decorator)](20-tracing-llm-calls.md)
- [21: Containers, multi-stage builds and healthchecks](21-containers-and-multi-stage-builds.md)
- [22: Presenting a project: showing trade-offs, not just features](22-presenting-a-project.md)
