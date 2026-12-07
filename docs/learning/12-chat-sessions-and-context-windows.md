# 12: Chat sessions, history windows and token budgets

**Analogy:** the case file. A call-centre agent with no memory forgets you after every
sentence. So the shop keeps a folder per caller (the **conversation**, with a case number),
files every exchange in it (the **messages**), and before answering the agent rereads only
the **last page or two** (the **window**). The desk is small (the context window), and
reading the whole folder every time is slow and expensive.

```mermaid
flowchart LR
    C[POST /chat<br/>conversation_id?, message] --> L{id given?}
    L -- no --> N[(new conversation<br/>random UUID)]
    L -- "yes, unknown" --> E[404]
    L -- yes --> H[(last 6 messages)]
    H --> W["window: drop oldest<br/>until ≤ 4000 chars"]
    W --> P["system · history (context only) ·<br/>sources + question"]
    N --> P
    P --> A[agent loop + decide]
    A --> S[("store user (redacted)<br/>+ answer, one commit")]
```

## Why we did it this way

- **The model is stateless.** Every call must resend what it should "remember". Chat state
  lives in Postgres, like session data in SQL behind a stateless ASP.NET API.
- **Window = last N messages + a character budget** (about 4 chars per token, so about
  1000 tokens). It is deterministic, easy to test and free. Summarising old turns would
  cost an extra call per turn (we have 15/min), and a summary can hallucinate.
- **History is context, never a source.** Old `[n]` markers are stripped because they
  point to sources no longer in the prompt. Prompt v4 says facts must come from the
  current sources or tools. The live check showed why: "Which courier has it?" was
  answered from the previous reply, and `decide()` blocked it as *ungrounded*. The fix
  was to re-fetch, not to trust memory.
- **Follow-up retrieval.** "And for cards?" matches nothing on its own, so the retrieval
  query includes the previous user message. This needs no extra LLM call. Query
  rewriting is the heavier alternative.
- **Privacy and security:** user text is stored redacted. Conversation ids are random
  UUIDs, so ids can't be enumerated. A turn is stored only after a successful answer,
  so an LLM failure leaves no half turn. Tickets link to their chat (`ON DELETE SET NULL`).
- **Live:** 5/5 multi-turn cases (policy follow-up, order follow-up, off-topic refusal,
  "yes please, a person").

## Interview questions

1. **How do you handle long conversations within a context window?** Use a sliding window
   of recent turns under a token budget. For long-term memory, add a rolling summary or
   retrieval over past messages, and accept the extra cost and the hallucination risk.
   Measure before adding complexity.
2. **Where does chat state live, and why not in the client or the model?** On the server,
   in the database. The model has no memory, and client-held history can be tampered
   with (injected "assistant" turns). The server is the source of truth, and the client
   only holds an id.
3. **How can history cause hallucinations, and how do you prevent it?** The model repeats
   an earlier (possibly wrong) answer as fact, or cites stale sources. Treat history as
   context only, strip old citations, require current grounding, and validate in code.
