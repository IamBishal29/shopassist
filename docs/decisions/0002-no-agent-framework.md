# 0002: No agent framework; a hand-written tool-calling loop

- Status: Accepted
- Date: 2026-12-06

## Context

The assistant needs a small agent: send messages plus tool schemas to the LLM, run the
tool it asks for, feed the result back, repeat until it answers. Frameworks (LangChain
agents, LlamaIndex, LangGraph, CrewAI) offer this out of the box.

## Decision

Write the loop ourselves in `app/services/agent.py` (~100 lines):

- Tools are plain async functions with a Pydantic input schema; the JSON schema sent to
  the model is generated from that Pydantic model.
- Arguments from the model are validated before the tool runs; validation errors go back
  to the model as a tool result, not as an exception.
- A hard `max_steps` limit ends the loop; on overflow we hand off to a human.
- Every step is logged (tool name, latency, token usage) without full user text.

## Alternatives considered

| Option | Trade-off |
| --- | --- |
| LangChain `AgentExecutor` / LangGraph | Less code, but abstractions hide the prompts and messages; harder to debug and to explain in an interview; frequent breaking changes. |
| LlamaIndex agents | Strong on RAG, but couples retrieval and agent to its own data model. |
| Provider "assistants" APIs | Server-side state, vendor lock-in, not on the free tier. |

## Consequences

- + Every message sent to the LLM is visible and testable with `FakeLLMClient`.
- + No framework upgrade churn; the loop is easy to read in a code review.
- − We own edge cases (parallel tool calls, malformed JSON, retries). Covered by unit tests.
- Revisit if we need multi-agent orchestration or long-running graphs (out of scope).
