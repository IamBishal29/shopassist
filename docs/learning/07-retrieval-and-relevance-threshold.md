# 07: Retrieval with top-k and a calibrated relevance threshold

**Analogy:** a librarian with a "don't bluff" rule. They bring back the k cards nearest to
your question on the meaning map, but if even the nearest card is far away ("what's the
weather?"), they bring back nothing rather than the least-bad card.

```mermaid
flowchart LR
    Q[question] -- blank --> E0["[] (no API call)"]
    Q --> V[embed query]
    V --> S["SELECT ... ORDER BY embedding <=> q LIMIT k<br/>(pgvector cosine distance)"]
    S --> T{similarity ≥ 0.61?}
    T -- keep --> R[chunks + document names<br/>best first]
    T -- none --> E1["[] → refusal / hand-off (#9, #12)"]
```

## Why we did it this way

- **Cosine similarity** = how closely two vectors point the same way (1 same meaning,
  ~0 unrelated). pgvector's `<=>` is cosine *distance* (1 − similarity); `ORDER BY ...
  LIMIT k` returns the k nearest (exact search; fine for hundreds of chunks).
- **Top-k alone always returns k results**, even for nonsense. Without a threshold the
  model gets 4 unrelated chunks and may build a confident, cited, wrong answer. The
  threshold turns "nothing relevant" into an empty list: a refusal, not a hallucination.
- **Measure, don't guess.** `scripts/calibrate_retrieval.py` embeds the sample policies
  and labelled questions with the real model. At 800-char chunks the scores *overlapped*
  (weakest on-topic 0.515 < strongest off-topic 0.575: "weather in Dhaka" matched on
  "Dhaka"). At 300-char chunks each embedding holds one topic and the groups separated
  (on-topic ≥ 0.631, off-topic ≤ 0.595), so we chose 300/60 chunks and threshold 0.61.
- **Caveat: the margin is thin (0.036) and the set is small**, so the M5 eval set must
  confirm it. The threshold is tied to the embedding model: re-calibrate if it changes.
- **Order questions score ~0.55** (below threshold): correct, they belong to the
  `get_order_status` tool, so an empty retrieval must not by itself trigger a hand-off.
- **Live checks find what mocks can't**: the first real run showed Gemini's embeddings
  response has no `index` field and that `gemini-2.5-flash` was retired.

## Interview questions

1. **Why a similarity threshold and not just top-k?** Top-k ranks; it does not judge
   relevance. A threshold gives the system a way to say "I don't know", which is the
   foundation of refusals and hand-offs and prevents answers built on unrelated text.
2. **How would you tune the threshold?** Build a labelled set of answerable and
   unanswerable questions, look at the distribution of best-chunk scores, pick a value in
   the gap (or trade off precision vs recall if they overlap), and re-validate with evals
   whenever the embedding model, chunking or corpus changes.
3. **When do you add an HNSW index?** When exact search gets slow (roughly tens of
   thousands of vectors and up). HNSW is approximate: faster queries for slightly lower
   recall, plus build time and memory. Tune `ef_search` and measure recall on your data.
