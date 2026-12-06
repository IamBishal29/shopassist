# 11: Hand-off tickets and guardrail triggers

**Analogy:** the escalation desk. A good junior agent never bluffs when stuck: they fill in
an escalation slip, give it to a supervisor and tell the customer "your reference is #17".
The slip is the **ticket**; the reasons to write one are the **guardrail triggers**.

```mermaid
flowchart TD
    Q[question] --> L[agent loop]
    L -- "create_handoff (terminal tool)" --> U[user_request]
    L -- step limit --> M[max_steps]
    L -- final text --> D{decide}
    D -- "answer / ASK:" --> OK[reply to customer]
    D -- uncited, no tool data --> G[ungrounded]
    D -- NO_ANSWER --> S{sources found<br/>or a tool ran?}
    S -- yes --> N[no_answer]
    S -- "no (off-topic)" --> R[plain refusal, no ticket]
    U & M & G & N --> T[(handoff_tickets<br/>reason + redacted question)]
    T --> F["fixed reply: ticket #id"]
```

## Why we did it this way

- **Two ways to trigger.** *Intent* ("I want a person") is something only the model can
  recognise, so it calls a tool. *Failure* (step overflow, nothing grounds the answer) is
  something our code already knows. We never ask the model whether it failed.
- **The tool only signals.** `create_handoff` takes no arguments, so nothing the model
  writes is stored. It is **terminal**: the loop stops at once, saving a model call (we
  have 15/min). The ticket is created in one place, so a double call gives one ticket.
- **The reply is fixed text in code**, never model-written: a hand-off can't promise
  refunds or dates.
- **No queue spam:** off-topic chatter ("write a poem") gets a refusal that tells the
  customer how to reach a person, but no ticket. This is narrower than the issue text, by
  decision.
- **Privacy:** the question is stored with phone numbers and emails masked, capped at 500
  chars. Linking tickets to a conversation comes with sessions (#13).
- **Safe fallback:** if saving the ticket fails, the customer still gets the polite
  refusal, and the error is logged. A guardrail must never become the outage.
- **Live result:** 8/8, including a Bangla "I want to talk to a person". Known gap: the
  fixed hand-off text is English.

## Interview questions

1. **What are your guardrail layers?** Input: delimiters and neutralised tags against
   injection. Retrieval: a relevance threshold. Prompt: grounding rules. Output: citations
   and tool data checked in code. Runtime: step and fan-out limits. Fallback: a human
   hand-off with a fixed message.
2. **How do you measure that refusals are correct?** Use a labelled eval set with
   answerable, unanswerable, off-topic, injection and human-request cases. Track refusal
   precision (refused when it should) and over-refusal (refused when it could answer), and
   watch hand-off reasons in the logs and tickets over time.
3. **Why not let the model write the hand-off message?** It is a commitment to the
   customer. Fixed text can't hallucinate promises, is easy to translate and review, and
   leaves less room for injection.
