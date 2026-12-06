# ShopAssist: Product Requirements

As of 2026-12-06 · Syed Ahasan Habib

## Summary

**ShopAssist is an AI support assistant for a small online shop. It answers customer
questions from the shop's own policies, looks up real order status, and hands the
conversation to a human when it is not sure, instead of guessing.**

It is a short GitHub showcase (about 2 weeks) that demonstrates practical AI engineering:
LLM integration, prompting, RAG with embeddings and a vector database, tool calling,
guardrails and evaluation. It shares its domain (orders, couriers, COD) with Hishab.

## Users

| User | Goal |
| --- | --- |
| Customer | Gets a correct answer in seconds ("What is your return policy?", "Where is order #1042?") |
| Shop owner / admin | Uploads policies and FAQs, sees recent chats and hand-off tickets |

## Features (the whole scope: basic only)

| # | Feature | Acceptance criteria |
| --- | --- | --- |
| 1 | Upload knowledge | Admin uploads PDF / TXT / MD files; text is extracted, split into chunks, embedded and stored; re-uploading the same file does not duplicate chunks |
| 2 | Ask with citations | Customer asks a question; the answer is grounded in retrieved chunks and shows which document(s) it came from |
| 3 | Streaming answers | Answers appear word by word (Server-Sent Events) |
| 4 | Order lookup tool | "Where is my order #1042?" makes the model call `get_order_status(order_id)`; the answer uses the tool result; unknown orders get a clear message |
| 5 | Guardrails and hand-off | If retrieval finds nothing relevant, or the user asks for a human, the assistant says it will connect a human and creates a hand-off ticket; it never invents policies |
| 6 | Chat sessions | Each conversation has an id; recent messages are kept as context |
| 7 | Admin view | List of documents, recent conversations and open hand-off tickets |
| 8 | Evaluation | 20–30 test questions with expected facts; a script reports answer correctness, citation correctness and correct refusals |

## Out of scope

Authentication beyond a simple admin key, payments, real courier APIs, multiple shops,
Bangla language, voice, fine-tuning.

## How a question is answered

```mermaid
flowchart LR
    Q[Customer question] --> R[Retrieve top chunks<br/>pgvector similarity]
    Q --> L[LLM with tools]
    R --> L
    L -- needs order data --> T[get_order_status tool]
    T --> L
    L -- nothing relevant --> H[Hand-off ticket]
    L --> A[Streamed answer + citations]
```

## Success criteria

- A demo of 5 questions (policy, order status, unknown order, off-topic, "talk to a human")
  works end to end.
- Evaluation: at least 85% correct answers and 100% correct refusals on the test set.
- One command (`docker compose up`) runs the whole app.
- README with an architecture diagram, a demo GIF and the evaluation results.

## Milestones

| Milestone | Scope |
| --- | --- |
| M1 Foundation | Scaffold, config, health check, Postgres + pgvector, `LLMClient` with a fake for tests, `llm-check` command, CI |
| M2 Knowledge and RAG | Upload, extract, chunk, embed, store; retrieve; grounded answer with citations; refusal when nothing relevant |
| M3 Agent and chat | Tool-calling loop, `get_order_status` with seeded demo orders, hand-off tickets, chat sessions, SSE streaming |
| M4 Frontend | Chat page with streaming and citation chips; admin page for documents, chats and tickets |
| M5 Quality and polish | Evaluation set and scorer, results in README, Docker Compose for everything, demo GIF |
