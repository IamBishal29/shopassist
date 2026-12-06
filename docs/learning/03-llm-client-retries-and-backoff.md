# 03: An LLM client behind an interface, with timeouts and retries

**Analogy:** a power adapter and a busy call centre. Our code has one socket shape, the
`LLMClient` protocol; `GeminiClient` is the adapter for Gemini's plug. Calling the model
is like phoning a busy call centre: hang up if nobody answers (timeout), redial a busy
line after a growing, slightly random pause (backoff + jitter), and don't keep redialling
a wrong number (no retry on 4xx).

```mermaid
flowchart LR
    S[services] --> P[LLMClient protocol]
    P --> F[FakeLLMClient<br/>tests]
    P --> G[GeminiClient<br/>httpx, timeout 30 s]
    G --> R{response}
    R -- 2xx --> OK[parse + log tokens]
    R -- "429 / 5xx / timeout" --> W[wait rand·min 8s, 0.5·2^n<br/>or Retry-After] --> G
    R -- "400/401/403/404" --> E[raise now]
```

## Why we did it this way

- **OpenAI-compatible endpoint + plain httpx**: no provider SDK; switching to OpenAI,
  Groq or a local Ollama is mostly `base_url` + model names. `get_llm_client()` is the
  single place that picks the provider (≈ registering `ILlmClient` in .NET DI).
- **Retry only transient failures**: 429 (rate limit), 5xx and network timeouts. A 400 or
  401 is our bug; retrying it only burns free-tier quota. `Retry-After` is honoured (capped).
- **Full jitter** (`random() * min(cap, base * 2^n)`) spreads clients out so they do not
  all retry at the same instant after an outage (thundering herd).
- **Streams retry only before the first token**: once text reached the user, a retry
  would repeat it.
- **Strict parsing**: tool-call arguments are a JSON string inside JSON; models sometimes
  emit broken JSON. We raise `LLMResponseError` instead of silently using `{}`.
- **Token usage logged per call** (model, prompt/completion tokens, latency, attempts),
  never the API key or the prompt text. Tokens are the cost and rate-limit unit.
- **Tests without network**: `httpx.MockTransport` (≈ a stub `HttpMessageHandler`) and an
  injected `sleep` make retry tests instant and deterministic.

## Interview questions

1. **Which errors do you retry, and which not?** Transient ones: 429, 5xx, timeouts,
   connection resets. Not 4xx client errors (bad request, auth, not found): they fail the
   same way every time and waste quota. Also cap attempts and total time.
2. **Why add jitter to exponential backoff?** Without it, every client that failed at the
   same moment retries at the same moments too, hammering a recovering service in waves.
   Randomising the delay spreads the load.
3. **How do you keep an LLM provider swappable?** Depend on a small interface you own
   (chat, stream, embed with your own message types), keep provider code in one module,
   choose the implementation in one factory, and test against a fake.
