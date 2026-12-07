# 15: An accessible chat UI that earns trust

**Analogy:** a good bank counter. Your request appears on the counter as soon as you hand
it over (**optimistic UI**). Answers come with a stamped receipt saying where the number
came from (**citation chips**). If the teller can't help, you get a clearly different
yellow escalation slip with a ticket number (**hand-off style**). A blind customer gets
the same service by ear (**accessibility**).

```mermaid
flowchart TB
    H[header: ShopAssist] --- L
    L["main role=log aria-live=polite<br/>(announces new replies)"] --- B1["you: article + 'You said:' (sr-only)"]
    L --- B2["assistant: aria-busy while streaming<br/>chips: [1, 3] Shipping and delivery"]
    L --- B3["hand-off: icon + label + Ticket #N + colour"]
    L --- F
    F["footer: role=alert error · label 'Message' · textarea · Send / Stop"]
```

## Why we did it this way

- **Live region + aria-busy:** the message list is `role="log"` (polite announcements).
  The reply being streamed is `aria-busy` until `done`, so a screen reader reads the
  finished answer once, not 40 fragments.
- **Never colour alone:** a hand-off differs by icon, a "Passed to our support team"
  label and a ticket badge, *then* colour. A refusal is dashed and muted, so "I don't
  know" never looks like a fact.
- **Citations people can check:** `[n]` in the text matches a chip that names the
  document. Chunks from the same file are grouped ("[1, 3] Shipping and delivery"),
  after the first live screenshot showed duplicate chips.
- **Focus management:** the textarea is never disabled while streaming, because a
  disabled field drops focus. Focus returns to it after each reply. Enter sends,
  Shift+Enter adds a line, and IME composition (e.g. Bangla input) never sends half a
  word.
- **Mobile:** `h-dvh` (not `100vh`, which mobile browser bars break), a safe-area inset
  for the iPhone home bar, bubbles capped at 85%, and long words wrap. Checked at 375 px.
- **Tests query like users:** by role and accessible name. If a label is missing, the
  test fails.
- **Screens find bugs that unit tests miss:** the live screenshots exposed a backend bug
  (an off-topic follow-up opened a ticket), filed as #39.

## Interview questions

1. **How do you make a chat UI accessible?** Use a polite live region for new messages,
   aria-busy while streaming, real labels, full keyboard use (Enter/Shift+Enter, visible
   focus, focus kept in the input), `role="alert"` for errors, and never colour alone.
2. **How do you show citations so users trust them?** Tie each claim marker to a visible
   source with a human-readable name, group repeats, and style refusals and hand-offs
   honestly so the UI never makes a guess look like a fact.
3. **What is optimistic UI, and what is the risk?** Show the user's action before the
   server confirms it. The risk is a failure afterwards. Here the user's message stays,
   and the error is announced with a clear retry path (type again).
