# 14: Reading a stream in the browser (fetch, ReadableStream, AbortController)

**Analogy:** a ticker tape. The tape comes out of the slot in pieces of any length, and a
piece can end mid-word. You collect pieces in a tray (the **buffer**) and only read a
message once you see its end mark (a blank line in SSE). Scissors (**AbortController**)
cut the tape whenever you want.

```mermaid
flowchart LR
    F["fetch POST /api/chat/stream"] --> B["response.body<br/>ReadableStream&lt;bytes&gt;"]
    B --> D["TextDecoder<br/>{stream: true}"]
    D --> P["buffer → split on blank line<br/>→ {event, data}"]
    P --> T["toChatEvent: runtime checks<br/>→ typed ChatEvent (or skip)"]
    T --> R["useReducer: messages,<br/>status, error, conversationId"]
    A["abort() / unmount"] -. AbortController .-> F
```

## Why we did it this way

- **fetch + ReadableStream, not EventSource:** `EventSource` can only GET, with no body
  and no custom headers. Our endpoint is POST with JSON, so we read `response.body`
  ourselves. The parser is about 40 lines, with no library.
- **Chunks lie about boundaries.** Network chunks can split an event, a `\r\n`, or even a
  multi-byte character such as ৳. We buffer text, find blank-line boundaries on the
  *raw* text, and decode with `{stream: true}`. Tests cover all three splits.
- **Trust nothing from the wire.** `JSON.parse` gives `unknown`. Type guards check each
  event's shape, and unknown or malformed events are skipped. `as SomeType` would be a
  promise the compiler can't check. This is the same idea as Pydantic on the backend.
- **The reducer is a state machine:** `start → event* → done | error | stop`. It is pure,
  so each transition is easy to reason about and test.
- **One request at a time:** the guard is a *ref*, because a double click arrives before
  React re-renders. A stream that ends without `done` or `error` counts as an
  interruption, not a success.
- **Cancellation:** `abort()` and unmount both call `AbortController.abort()`. Fetch
  rejects with `AbortError` and we keep the partial text. On the server, the disconnect
  cancels the generator (note 13).
- **Not TanStack Query:** a stream is neither a cached query nor a one-shot mutation.
  Query stays for the admin lists in #17 and #18.

## Interview questions

1. **Why fetch + ReadableStream instead of EventSource for a POST?** EventSource is
   GET-only, can't send a body or auth headers, and auto-reconnects (which would re-send
   a chat message). fetch gives full control over the request, errors and cancellation.
2. **How do you cancel a stream?** Pass `AbortController.signal` to fetch, call
   `abort()`, and treat the resulting `AbortError` as a user action, not an error. Also
   abort on unmount so connections don't leak.
3. **What breaks when parsing a byte stream?** Events, line endings and UTF-8 characters
   split across chunks. Buffer until a full boundary and decode with streaming mode on.
