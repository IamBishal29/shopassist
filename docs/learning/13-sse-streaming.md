# 13: Streaming answers with Server-Sent Events

**Analogy:** course-by-course service. Instead of bringing the whole meal after a long
wait, the waiter brings each course as it is ready. **SSE** is that: one HTTP response
stays open and the server writes small named events into it. It is one-way (server to
client). A **WebSocket** is a phone call: two-way, its own protocol, more to run.

```mermaid
sequenceDiagram
    participant B as Browser
    participant API as POST /chat/stream
    participant S as ChatService
    B->>API: {conversation_id?, message}
    Note over API: 422 here if invalid (before the stream)
    API->>S: reply(): agent + guardrails + store turn
    S-->>API: verified ChatReply
    API-->>B: 200 text/event-stream
    API-->>B: event: token × n
    API-->>B: event: citation × n
    API-->>B: event: handoff (if ticket)
    API-->>B: event: done {conversation_id, kind}
    Note over API,B: or a single event: error {code}
```

## Why we did it this way

- **SSE over WebSockets:** a chat answer only flows server to client. SSE is plain HTTP
  (auth, proxies and request ids work unchanged) and has a built-in browser API.
  FastAPI 0.165 has native support (`EventSourceResponse`), so we needed no new library.
- **Verify, then stream (decision):** our guardrails need the whole answer (citations,
  `NO_ANSWER`, ungrounded). Streaming raw model tokens would show text we might have to
  withdraw. So the answer is checked and stored first, then sent as events. The cost is
  that the first token waits for the full answer (~1-3 s). The event protocol stays the
  same if we switch to true token streaming later.
- **Errors after the headers are events.** Once `200` is sent the status can't change,
  so failures are `event: error {code}`. Validation runs in the Pydantic model, so a
  blank message still gets a real 422 before the stream opens.
- **Client disconnects:** the generator is cancelled (`CancelledError` is not an
  `Exception`, so our handler doesn't swallow it). Before the commit, nothing is stored.
  After it, the approved turn is safe, which is why we store first and stream second.
- **Backpressure:** an async generator only produces the next event when the server can
  send it, so a slow client slows us down instead of filling memory.
- **Proxies:** `x-accel-buffering: no` and `cache-control: no-cache` stop nginx and CDNs
  from buffering the stream into one late burst.

## Interview questions

1. **Why SSE over WebSockets here?** The data flows one way. SSE is ordinary HTTP, so it
   works through proxies and auth unchanged and is simpler to scale. WebSockets pay off
   for two-way, low-latency traffic (collaboration, games).
2. **What happens when the client disconnects mid-stream?** The server notices and
   cancels the generator. Clean up in `finally` or context managers, never catch
   cancellation as a normal error, and decide in advance what state must already be
   saved (here: the turn, before streaming).
3. **How do you combine streaming with output guardrails?** Either buffer and verify
   first (safe, slower first token), or stream with a hold-back buffer and a "retract"
   event (fast, but users may see withdrawn text). Choose by how costly a wrong token is.
