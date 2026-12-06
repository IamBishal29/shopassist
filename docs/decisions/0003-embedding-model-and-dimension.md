# 0003: Embedding model and dimension

- Status: Accepted
- Date: 2026-12-06

## Context

Chunks are stored in `chunks.embedding vector(N)`. N is part of the schema: every vector
must have exactly N values, and changing N (or the model) means re-embedding every chunk.
We use `gemini-embedding-001` (free tier, OpenAI-compatible `/embeddings`). It returns
3072 values by default and is trained with Matryoshka representation learning, so a
shorter prefix (768, 1536) is still a good embedding; the API truncates for us via
`dimensions`.

## Decision

- Model `gemini-embedding-001`, **N = 768**.
- N is a code constant (`app/llm/base.py: EMBEDDING_DIMENSIONS`), not an env setting:
  changing it requires a migration, so it must not be changeable by editing `.env`.
- Enforced in three places: `GeminiClient.embed` sends `dimensions=768` and rejects other
  lengths; `NewChunk` validates length; Postgres rejects anything that is not `vector(768)`.
- The migration freezes `768` as a literal so old migrations never change retroactively.
- No vector index for now: exact (sequential) cosine search is fast for a few hundred
  chunks. Add an HNSW index when chunks reach roughly 10k+.

## Alternatives considered

| Option | Trade-off |
| --- | --- |
| 3072 (model default) | Best quality, but 4x storage and compute; plain `vector` HNSW indexes support at most 2000 dimensions (would need `halfvec`). |
| 1536 | Closer to full quality, HNSW-indexable; 2x the cost of 768 for no visible gain on a few policy documents. |
| Local model (e.g. sentence-transformers) | No API quota, but adds a large dependency and CPU load to the backend container. |

## Consequences

- + Small rows, fast exact search, HNSW available later without schema change.
- − Slight quality loss vs 3072; measured by the eval set in M5 (#19).
- Changing model or N later: new migration (new column or table), re-embed job, switch
  reads, drop the old column. Never mix vectors from different models in one column.
