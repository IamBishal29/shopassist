# 06: Idempotent ingestion behind an admin API

**Analogy:** a library intake desk. The librarian scans the barcode first: if we already
have this exact edition, they stop before doing any expensive work. Otherwise they read the
book, make the index cards, pin each one on the meaning map, and file the book and all its
cards together. Only staff with a key may use the desk.

```mermaid
flowchart TD
    U[POST /admin/documents] --> A{X-Admin-Key ok?}
    A -- no --> E401[401]
    A -- yes --> S{size ≤ 5 MB?}
    S -- no --> E413[413]
    S -- yes --> H{sha256 stored?}
    H -- yes --> D200["200 created: false<br/>(no extraction, no embedding)"]
    H -- no --> X[extract + chunk]
    X -- bad file / > 200 chunks --> E422[422]
    X --> M[embed in batches of 50]
    M -- provider error --> E502[502, nothing saved]
    M --> T[(one transaction:<br/>document + chunks)]
    T --> C201[201 created: true]
```

## Why we did it this way

- **Idempotency** ("twice = once"): admins double-click, clients retry after timeouts. The
  hash check makes a re-upload free; `UNIQUE(sha256)` resolves the rare race of two
  identical uploads arriving together (the loser returns the winner's document).
- **Cheap before expensive.** Hash → extract → chunk-count limit → embed. Bad or oversized
  files are rejected before any API quota is spent.
- **All or nothing.** Embeddings are computed first; the document and its chunks are saved
  in one transaction only after every step succeeded. A provider failure leaves no trace.
- **Thin router, rich service.** The router maps HTTP ↔ domain (`ExtractionError` → 422,
  `LLMError` → 502); `IngestionService` holds the logic and knows nothing about HTTP.
- **Auth on the router, not per endpoint**, compared with `secrets.compare_digest`
  (constant time). The knowledge base is what the assistant believes: an open upload
  endpoint would be a direct prompt-injection channel.
- **Boot without an LLM key**: health and listing work; LLM endpoints answer 503. In
  production the app refuses to start with the default admin key.
- **Bounded reads**: read at most limit + 1 bytes, so a huge upload cannot exhaust memory.

## Interview questions

1. **How do you make an upload endpoint idempotent?** Derive a key from the content (hash)
   or accept an idempotency key header; check it before side effects; back it with a unique
   constraint; on a race, return the existing resource. Return 200 vs 201 to tell callers.
2. **What if embedding fails halfway through a document?** Compute all embeddings before
   writing, then save in one transaction, so nothing partial is stored; retries are safe
   because of idempotency. At larger scale: a background job with status and resumable
   batches.
3. **Why is an unauthenticated upload endpoint a security risk in RAG?** Uploaded text
   becomes "trusted" context for the model. Anyone who can write to the knowledge base can
   inject instructions or false policies (indirect prompt injection), so writes need auth,
   limits and review.
