# 10: The tool-calling agent loop

**Analogy:** a support agent with a phone and a stopwatch. They answer from the policy
binder, or pick up the phone (a tool), listen, then decide again. After four rounds
without an answer the stopwatch rings and a human takes over. A failed call is heard
("invalid order number"), never a crash.

```mermaid
flowchart TD
    Q[question] --> R[retrieve sources<br/>maybe none]
    R --> M["messages: system v2 + &lt;sources&gt; + question"]
    M --> C{LLM.chat with tools<br/>step ≤ 4}
    C -- tool calls ≤ 3 --> T[registry.execute<br/>never raises]
    T -- "tool message (JSON, tool_call_id)" --> C
    C -- final text --> D{decide}
    C -- step limit --> H[refusal: max_steps → hand-off]
    D -- "NO_ANSWER / empty" --> X[refusal]
    D -- "ASK: …" --> K[clarifying question]
    D -- "valid [n] or ok tool data" --> A[answer + citations + tools_used]
    D -- neither --> X
```

## Why we did it this way

- **ReAct in ~50 lines of our own code** (ADR 0002): reason → act (tool) → observe →
  repeat. Every message is visible; tests script the model with `FakeLLMClient`.
- **Hard limits**: `max_steps=4` stops loops and runaway cost; at most 3 tool calls per
  step stops fan-out. Overflow becomes a refusal marked `max_steps` for hand-off (#12).
- **The loop has no policy.** It only chats, runs tools and stops. What counts as
  grounded lives in one pure function, `decide()`: cited source **or** successful tool
  data (`not_found` is real data too); `ASK:` is a clarification; otherwise refuse.
  A tool *error* never grounds a claim.
- **Empty retrieval no longer refuses on its own**: order questions score below the
  threshold but need the tool. Trade-off: an off-topic question now costs one model call
  (which answers `NO_ANSWER`).
- **Provider quirks stay in `app/llm/`**: Gemini 3 returns HTTP 400 unless the opaque
  `thought_signature` from its tool call is sent back. `ToolCall.provider_data` carries
  it; nothing outside the client looks inside.
- **Rate limits are real**: the free tier allows 15 requests/min. Gemini puts its hint in
  the JSON body (`retryDelay`), which we now honour. Evals must pace themselves.
- **Live result**: 25/25 correct across policy, off-topic, injection and order cases,
  including one answer that used the tool *and* cited a policy.

## Interview questions

1. **How do you stop an agent from looping forever?** A hard step limit, a cap on tool
   calls per step, timeouts on every call, and a defined fallback when limits are hit
   (hand-off), plus logging of steps so loops are visible.
2. **Why not use LangChain's agent?** For a single, well-defined loop, our own ~50 lines
   are easier to read, test and debug; we see every message and control errors,
   provider quirks (thought signatures) and limits. Frameworks pay off for complex graphs.
3. **How do you decide an agent's answer is trustworthy?** Validate the final output in
   code: it must be backed by retrieved sources (valid citations) or successful tool
   results; tool errors and uncited claims are rejected; clarifications are explicit.
