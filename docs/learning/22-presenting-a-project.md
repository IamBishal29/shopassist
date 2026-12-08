# 22: Presenting a project: showing trade-offs, not just features

## The concept
A showcase README is a **pitch backed by evidence**. A reviewer gives it about a minute, so
it has to answer three questions in order: *What does it do?* (a demo), *How do you
know it works?* (measured results), and *How is it built and why?* (architecture and
trade-offs). A list of technologies proves nothing. Choices, with the price you paid for
each one, show judgement.

**Analogy:** a house listing. Photos first (demo), then the inspection report (evals),
then the floor plan (architecture). A good agent also tells you the roof is 15 years old
(trade-offs and next steps). That honesty is why you believe the rest.

## Why we did it this way
- **Demo GIF of the PRD's five questions:** it shows grounding, a tool call, no invented
  data, a refusal and a hand-off in 33 seconds. It was recorded from the Docker stack over
  CDP and compressed by merging frames that differ by fewer than 400 pixels (caret blink,
  "thinking" dots), so the GIF is 0.29 MB.
- **Eval table with model, prompt version and date:** a number with no context is a claim.
  A number you can reproduce is evidence.
- **Trade-off table and "what I would do next":** they answer the interviewer's follow-up
  before it is asked.
- **A test for the docs:** links and images must resolve, and every learning note must
  be indexed, so the README cannot rot silently.

```mermaid
flowchart LR
  D[Demo GIF<br/>what it does] --> E[Eval table<br/>proof it works]
  E --> A[Architecture<br/>how it's built]
  A --> T[Trade-offs + next steps<br/>judgement]
```

## Interview questions
1. **Walk me through this project in 2 minutes.** "ShopAssist is a support assistant for
   an online shop. It answers from the shop's policies with RAG and citations, checks
   orders through a typed tool, and hands off to a human instead of guessing. FastAPI,
   Postgres + pgvector, a hand-written tool loop with a step limit, SSE streaming to
   React. I measured it with 25 labelled cases, including injection and off-topic: 100%
   correct, zero over-refusals. It's traced with redacted text and runs with one
   `docker compose up`."
2. **What would you do next with more time?** Hybrid search (BM25 + vectors) with a
   re-ranker, an LLM-judge eval for answer quality next to the deterministic one,
   localised hand-off text, real admin auth and per-user rate limits.
3. **Why should I trust your 100%?** It covers 25 cases, so it is a regression gate, not
   a benchmark. It is deterministic and reproducible (model, prompt and date are
   recorded), and it includes adversarial cases. Its blind spot is wording quality,
   which is why an LLM judge is next.
