# 16: Context helps you find; it must not decide relevance

**Analogy:** a librarian. "And the one about cards?" right after "bKash refunds?" sends
them back to the refunds shelf, because the follow-up borrows the earlier topic. But
"do you sell laptops?" doesn't become a library question just because the *previous*
question was one. Context helps **find** material. It shouldn't decide whether **this**
question is in scope.

```mermaid
flowchart TD
    Q[question] --> A["retrieve(question)"]
    A -- hit --> S1["sources · on_topic = true"]
    A -- "miss, no history" --> S0["no sources · on_topic = false"]
    A -- "miss, has history" --> C["retrieve(previous user turn + question)"]
    C --> S2["sources for answering · on_topic = false"]
    S1 & S0 & S2 --> D{"NO_ANSWER?"}
    D -- "on_topic or a tool ran" --> T[ticket for a human]
    D -- otherwise --> R[plain refusal, no ticket]
```

## What went wrong, and the fix

- **Bug (#39):** since #13, the retrieval query always included the previous turn. After
  "Do you deliver outside Dhaka?", the off-topic "Do you sell laptops?" retrieved
  shipping chunks, counted as shop-related, and opened a `no_answer` ticket. That is
  the queue spam #12 was designed to prevent.
- **Root cause:** one signal (retrieved sources) was used for two jobs: *grounding the
  answer* and *classifying the question*. Borrowed context is fine for the first job
  and wrong for the second.
- **Fix:** retrieve with the question alone first. Fall back to the combined query only
  on a miss, and then mark the question *not* on topic. The cost is one extra embedding
  call, only for follow-ups that miss, and no extra chat-model call.
- **How it was found:** not by unit tests (the stub retriever ignored the query) but by
  looking at real screenshots. The new tests use a retriever that answers per query,
  so the same bug can't slip through again.
- **Live:** 5/5, including the original sequence (now a refusal with no ticket) and the
  card follow-up (still answered with a citation).

## Interview questions

1. **How do you handle follow-up questions in RAG?** Use history-aware retrieval:
   prepend the previous turn (cheap), rewrite the query with an LLM (better, costs a
   call), or both. Measure on follow-up cases in the eval set.
2. **What is a test double that is "too friendly"?** A stub that ignores its input (our
   retriever returned the same chunks for any query) can't catch bugs about *which*
   input was used. Make fakes respond to their arguments.
3. **Why keep separate signals for grounding and routing?** They have different error
   costs. A borrowed source that helps answer is harmless. A borrowed source that
   escalates chatter to humans wastes support time. Coupling them hides that trade-off.
