# 02: Structured logging, request ids and PII hygiene

**Analogy:** parcel tracking. Every depot scans the parcel and writes the same tracking
number, so you can follow one parcel across the whole network. The **request id** is the
tracking number of one HTTP request; **structured (JSON) logs** are scans filled in on a
form instead of handwritten notes, so a machine can search them.

```mermaid
flowchart LR
    C[client] -- "X-Request-ID? (validated)" --> M[RequestIdMiddleware<br/>sets contextvar]
    M --> H[handlers / services / LLM]
    H -- "log.info(..., extra)" --> F[record factory<br/>stamps request_id]
    M -- access log: method, path,<br/>status, latency_ms --> F
    F --> J[JsonFormatter<br/>one JSON line on stdout]
    M -- "X-Request-ID: ab12" --> C
```

## Why we did it this way

- **Stdlib, no new library.** One `JsonFormatter` on the root logger means our logs *and*
  uvicorn/SQLAlchemy logs come out as JSON. .NET equivalent: Serilog with a JSON sink and
  `LogContext.PushProperty("RequestId", ...)`.
- **contextvar ≈ `AsyncLocal<T>`.** Each concurrent request has its own id, so ids never
  bleed between requests. The record factory stamps the id when the record is *created*,
  which stays correct even if formatting happens later on another thread.
- **Pure ASGI middleware** instead of `BaseHTTPMiddleware`: safe with SSE streaming (#14).
- **Don't trust headers blindly.** An incoming `X-Request-ID` (from a gateway) is reused
  only if it matches `[A-Za-z0-9._-]{1,64}`; otherwise a client could inject fake log
  fields or huge strings (log injection).
- **PII hygiene.** We log the path, never the query string; user text goes through
  `redact()` (emails and phone numbers masked, newlines collapsed, truncated to 40 chars)
  plus its length. Order ids like `#1042` stay visible because they help debugging and are
  demo data. Tests assert that a full message and an email never reach the logs.

## Interview questions

1. **Why structured logs over plain text?** Fields are queryable (`status >= 500`,
   `avg(latency_ms)`), stable under message wording changes, and need no regex parsing;
   they feed dashboards and alerts directly.
2. **How do you trace one request across services?** Generate or accept a correlation id
   at the edge, put it in a context-local, attach it to every log line and pass it on
   outgoing calls (`X-Request-ID` or W3C `traceparent` with OpenTelemetry).
3. **What must never be logged, and how do you enforce it?** Secrets (API keys, tokens),
   full user messages, and personal data (emails, phones, addresses). Enforce it with a
   redaction helper, logging metadata (length, ids) instead of content, and tests that
   fail if sensitive strings appear in captured logs.
