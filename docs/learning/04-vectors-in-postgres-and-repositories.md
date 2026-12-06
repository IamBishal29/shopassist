# 04: Storing documents and embeddings in Postgres

**Analogy:** a library card catalogue with a meaning map. A **document** is a book; its
**SHA-256 fingerprint** stops the same book being shelved twice. Each **chunk** is an index
card with one passage, plus a pin on a map (its **embedding**): passages that mean similar
things ("return within 30 days", "refund window") sit close together, even with no shared
words.

```mermaid
erDiagram
    documents ||--o{ chunks : "ON DELETE CASCADE"
    documents {
        int id PK
        string name
        string sha256 UK "same file stored once"
        timestamptz created_at
    }
    chunks {
        int id PK
        int document_id FK
        int ordinal "UNIQUE(document_id, ordinal)"
        text text
        vector_768 embedding "pgvector"
    }
```

## Why we did it this way

- **Integrity in the database, not only in Python.** `UNIQUE(sha256)` makes uploads
  idempotent even with two concurrent requests; `ON DELETE CASCADE` means no orphan chunk
  can be retrieved and cited after its document is gone; `vector(768)` refuses wrong-size
  vectors. Python checks give nice errors; DB constraints are the guarantee.
- **The dimension is a contract** (ADR 0003): checked by the LLM client, by `NewChunk`, and
  by Postgres. A model returning 3072 values fails loudly instead of corrupting retrieval.
- **Repository returns Pydantic, never ORM objects** (≈ returning DTOs, not EF entities):
  no lazy-loading surprises in async code, no accidental writes, a stable API contract.
- **Repository flushes, caller commits** (unit of work): a document and its chunks are
  saved all-or-nothing. A duplicate is caught in a **savepoint**, so the session survives.
- **Hand-written migrations + `alembic check` in CI**: CI fails if models and migrations
  drift (≈ EF Core's pending-model-changes check).
- **Test isolation by rollback**: each DB test runs in a transaction that is rolled back.

## Interview questions

1. **Why store vectors in Postgres instead of a vector database?** One system for relational
   data and vectors: joins, transactions, constraints, backups, one connection string.
   Dedicated vector DBs pay off at very large scale or with special filtering needs.
2. **What happens when you change the embedding model?** Old and new vectors live in
   different spaces and cannot be compared. Add a new column/table, re-embed every chunk
   in a backfill job, switch reads, then drop the old one. Never mix models in one column.
3. **How do you make ingestion idempotent?** Hash the content (SHA-256), put a UNIQUE
   constraint on the hash, check it before doing expensive work (embedding), and treat a
   unique-violation race as "already exists".
