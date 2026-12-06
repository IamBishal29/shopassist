# 05: Text extraction and chunking with overlap

**Analogy:** making index cards from a textbook. Cards must be small enough to find fast
and big enough to make sense alone. Cut at natural seams (end of a paragraph or sentence),
and start each card with the last sentence of the previous one, so an answer that sits on
a cut still appears whole on one card.

```mermaid
flowchart LR
    F[upload: name + bytes] --> X{extension?}
    X -- .txt/.md --> D[UTF-8 decode<br/>strip BOM]
    X -- .pdf --> P[%PDF- header?<br/>pypdf, page by page]
    X -- other --> E[ExtractionError]
    D --> N[normalise<br/>newlines, NUL, blank runs]
    P --> N
    N -- empty --> E
    N --> S[paragraphs → sentences<br/>long sentence → word cuts]
    S --> K[pack ≤ 800 chars<br/>keep paragraphs whole]
    K --> O[next chunk starts with<br/>≤ 150 chars of whole sentences]
```

## Why we did it this way

- **Fail loudly on extraction.** A scanned PDF has no text layer; a silently empty document
  would later look like "the shop has no policy on that". We reject it with a clear,
  admin-safe message (no stack traces through the API).
- **Check content, not only the name.** A `.pdf` must start with `%PDF-`; text must be
  valid UTF-8. Cheap defence against mislabelled or malicious uploads.
- **Chunk size is a trade-off.** Small chunks give precise matches but lose context; big
  chunks blur the embedding (one vector for returns + shipping + warranty) and cost more
  prompt tokens. ~800 chars (~150-200 tokens) suits short policies; evals (#19) will tell.
- **Boundaries before characters.** Pack whole sentences; start a fresh chunk rather than
  split a paragraph that would fit whole in the next one. Only a sentence longer than a
  chunk is cut, at word gaps, leaving room for the overlap.
- **Overlap** repeats trailing whole sentences (or trailing words if none fits), so facts on
  a seam are retrievable from either side. The cost: some duplicate tokens and storage.
- **Test the invariants, not one example**: for many size/overlap pairs, every chunk is
  ≤ size and no word is lost; with overlap 0 the chunks partition the text exactly.
  Two real bugs (lost overlap, shredded words) were found this way.

## Interview questions

1. **How do you pick chunk size and overlap?** Start from the content (short FAQs vs long
   manuals) and the embedding model's sweet spot, typically 200-500 tokens with 10-20%
   overlap; then tune on an eval set by measuring retrieval hit rate and answer quality.
2. **Why overlap chunks?** A fact can straddle a boundary; overlap keeps it whole in at
   least one chunk. The trade-off is duplicated tokens and near-duplicate search results.
3. **What goes wrong with PDFs?** No text layer (scans need OCR), multi-column layouts and
   headers/footers mixed into the text, broken word order, hyphenation, tables flattened,
   encryption. Validate the result is non-empty and sane, and keep the raw file to re-run.
