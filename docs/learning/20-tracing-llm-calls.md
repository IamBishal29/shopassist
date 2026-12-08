# 20 · Tracing LLM calls (observability, traces and spans, decorator)

## The concept
**Observability** lets you work out *why* a system did something by looking at what it
recorded. Logs are single lines, metrics are counters, and **traces** tell the story of
one request. A trace is a tree of **spans**: timed steps with inputs, outputs and errors.
In LLM tools such as Langfuse, a span for a model call is a **generation**. It also holds
the model name and token usage.

**Analogy:** a parcel tracking page. The parcel is the trace, and each scan ("picked up",
"at hub", "out for delivery") is a span with a time and a place. When a parcel is late,
you don't read the warehouse logs. You open its tracking page.

## Why we used it here
An agent turn can make several LLM calls (tool request → tool result → answer) plus an
embedding. If an answer is slow, wrong or expensive, the trace shows which step was
responsible, how many tokens each used, and which tool the model asked for.

- **Decorator:** `TracingLLMClient` wraps any `LLMClient` (like Scrutor's `Decorate<>`
  in .NET). Services are unchanged. The factory wraps the client only when both
  `LANGFUSE_*` keys are set, so with tracing off there is no wrapper at all.
- **One trace per HTTP request:** the trace id comes from our request id
  (`create_trace_id(seed=request_id)`). A log line, the `X-Request-ID` header and a
  Langfuse trace all share one key.
- **Privacy by construction:** text goes through `redact()` and is cut to 200 chars. Tool
  arguments and embedding inputs are never sent (counts only). Errors send only the
  exception type.
- **Fail-safe:** tracer errors are logged and swallowed. The SDK exports in a background
  thread, so a Langfuse outage never becomes a chat outage.

```mermaid
flowchart LR
  S[AnswerService / agent] -->|LLMClient| T[TracingLLMClient]
  T -->|same call| G[GeminiClient]
  T -. redacted span .-> L[(Langfuse Cloud)]
  T -. request id = trace id .-> J[JSON logs]
```

## Interview questions
1. **What do you trace in an LLM app, and why?** Every model call: model, latency,
   tokens (cost), tool calls requested, errors and retries. These are all grouped per
   user request, so one bad answer can be replayed step by step. Prompt version and
   retrieval results help explain why the model answered the way it did.
2. **How do you keep tracing from leaking PII?** Treat the tracing vendor as a third
   party. Send redacted and truncated text, structure instead of payloads (tool names,
   counts), and exception types instead of messages. Make privacy a property of the
   wrapper, not something each caller has to remember. Test it with a fake tracer.
3. **Why a decorator and not tracing calls inside each service?** Single
   responsibility and the open/closed principle: tracing is a cross-cutting concern. One
   wrapper covers every call site, can be switched off in config, is testable on its
   own, and keeps the vendor SDK in `app/llm/`, just like the provider SDK.
