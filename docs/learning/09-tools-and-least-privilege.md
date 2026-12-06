# 09: Tools: typed function calling and least privilege

**Analogy:** a receptionist with a phone directory. The receptionist (LLM) can ring
extensions (tools). Each entry has a name, when to use it, and an exact form to fill in
(input schema). The warehouse checks the form before acting (validation) and reads back
only what the caller needs (status, courier, ETA), never the customer's address.

```mermaid
sequenceDiagram
    participant M as Model
    participant R as ToolRegistry
    participant T as get_order_status
    participant DB as orders (no PII)
    R->>M: specs(): name, description, JSON Schema from Pydantic
    M->>R: tool_call get_order_status {"order_id": "#1042"}
    R->>R: validate (strip "#", int 1..99,999,999, no extra fields)
    alt invalid / unknown tool / crash
        R-->>M: {"error": "invalid_arguments" | "unknown_tool" | "tool_failed"}
    else valid
        R->>T: run(order_id=1042)
        T->>DB: SELECT by id
        T-->>M: allow-listed plain data or {"status": "not_found"}
    end
```

## Why we did it this way

- **One source of truth for the form**: the JSON Schema the model sees is generated from
  the same Pydantic model that validates the arguments (≈ a request DTO with validation
  attributes in ASP.NET), so they cannot drift apart.
- **Model output is untrusted input.** Arguments are validated like a public form:
  types, ranges, `extra="forbid"` (no smuggled `include_customer_phone`), and error
  messages that do not echo the input back.
- **`execute` never raises.** Errors become structured results the model can read and
  recover from (ask for the order number again); an exception would end the conversation.
  Crash details stay in our logs.
- **Least privilege, by design and by code.** The table has no name/phone/address at all
  (nothing to leak), and the tool returns an explicit allow-list of fields, so a future
  column is never exposed by accident. Whatever a tool returns enters the model's context
  and may be quoted to the user.
- **Known gap (accepted, PRD scope):** anyone with an order number sees its status; a real
  shop would verify ownership (phone last digits, login). Acceptable here because no
  personal data is returned.
- **Text + CHECK instead of a Postgres ENUM**, from one shared `Literal`: adding a status
  later is a simple migration.
- **Live check**: Gemini accepted the schema and called `get_order_status {"order_id":
  1042}`. Without our prompt and sources it also invented a return policy, which is
  exactly why the agent loop (#11) must combine grounding and tools.

## Interview questions

1. **Why validate tool arguments produced by the model?** The model is not a trusted
   caller: it can hallucinate formats, be steered by prompt injection, or add fields.
   Validate types, ranges and unknown keys, then return a readable error it can fix.
2. **What data should a tool return to the model?** The minimum needed to answer, as plain
   structured data: an allow-list of fields, no secrets or personal data, no ORM objects.
   Anything returned may end up in the reply or the logs.
3. **How would you add authorization to tools?** Pass the authenticated user in the tool
   context (never trust an identity the model supplies), check ownership inside the tool,
   and scope queries by user id; for risky actions add confirmation or human approval.
