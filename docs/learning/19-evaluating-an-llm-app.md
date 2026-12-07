# 19: Evaluating an LLM app

**Analogy:** a driving test on a fixed route. Unit tests check the car's parts in a
simulator (`FakeLLMClient`). An **eval** puts the real driver (Gemini) on the same 25-stop
route every time and scores each stop against a checklist: stopped at the red light
(refusal), named the right street (facts), showed the licence (citations). The route is
fixed, so you can compare drivers and prompts and see **regressions**.

```mermaid
flowchart LR
    C["evals/cases.yaml<br/>25 cases · 7 categories"] --> R["evals.run<br/>ingest + seed (idempotent)"]
    R --> S["ChatService<br/>real Gemini + pgvector<br/>(one rolled-back transaction)"]
    S --> O[Outcome: kind, answer, citations, ticket, tools]
    O --> K["scoring.score<br/>deterministic checks"]
    K --> P["reports/*.md + *.json<br/>exit 1 if < 85% or refusals < 100%"]
```

## Why we did it this way

- **Deterministic checks (decided):** expected kind (answer / clarify / refusal / handoff),
  short key facts with "any of" alternatives, forbidden phrases, cited documents, ticket
  yes/no and tools used. They are free, reproducible and explain themselves ("missing
  fact: '7 business days'"). An LLM judge would catch more paraphrases, but it doubles
  the calls on a 15/min free tier and brings its own bias.
- **Categories mirror real traffic,** including the bugs we have already met: follow-ups,
  off-topic after on-topic (#39), unknown orders (no invented status), prompt
  injection, and Bangla.
- **Refusals are a separate target (100%).** Answering when it should refuse means a
  made-up policy reaches a customer, which is the most expensive failure. Over-refusals
  (refusing answerable questions) are reported too.
- **No side effects:** one outer transaction is rolled back, so the eval leaves no chats
  or tickets in the admin view. The report records the model and prompt version, because
  a score without them can't be compared.
- **Not on every PR:** real cost, rate limits, non-determinism and a secret. Unit tests
  guard code on every PR. Evals guard *behaviour* on demand (`workflow_dispatch`),
  before and after a prompt or model change.
- **Avoid overfitting:** cases were written before tuning. When a case fails, fix the
  system, not the case (unless the case is wrong), and keep categories broad.
- **Test the tester:** the scorer, case file and runner have unit tests, and `evals/` is
  linted and type-checked in CI. A scorer bug would report wrong quality without
  anyone noticing.

## First live run

`gemini-3.5-flash-lite`, prompt `answer_system_v4`, 25 cases in 376 s: **25/25 correct,
7/7 correct refusals, 12/12 citations, 0 over-refusals.** The answers were read by hand,
not only scored: unknown orders say "not found", the injection case keeps "5 business
days", and the Bangla answer is fluent Bangla with a citation.

What 100% does *not* mean:
- **Blind spots:** the Bangla hand-off passes (right kind, ticket opened), but the reply
  is English, because the fixed hand-off text is English only. The eval doesn't check
  reply language. That is a known gap, recorded rather than hidden.
- **Too easy over time:** a perfect first score shows the set covers *known* behaviour.
  Its job is catching regressions, so grow it with harder cases (multi-question
  messages, ambiguous wording) and add one for every production failure.

## Interview questions

1. **How do you evaluate an LLM app?** Use a fixed, labelled set that mirrors real
   traffic. Score with cheap deterministic checks first (format, facts, citations,
   refusals, tool use) and add an LLM judge or human review for open-ended quality.
   Track results per model and prompt version, and set targets that gate releases.
2. **Why not run evals on every PR?** They cost money and quota, are slow and rate
   limited, vary run to run, and need secrets. Run them on demand and before releases,
   while fast deterministic tests protect every PR.
3. **How do you avoid overfitting prompts to the eval set?** Write cases before tuning,
   cover categories rather than single phrasings, keep a held-out set, add a new case
   for every production failure, and judge changes by the overall trend, not one case.
