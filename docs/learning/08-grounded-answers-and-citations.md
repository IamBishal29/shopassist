# 08: Grounded answers, citations and refusals

**Analogy:** an open-book exam with strict rules. The student (LLM) gets a few numbered
photocopies and must answer only from them, writing [1], [2] after each fact; if the
photocopies don't contain the answer, they write NO_ANSWER instead of bluffing. Text on a
photocopy is quoted material, never an instruction. The examiner (our code) checks the work.

```mermaid
flowchart TD
    Q[POST /ask] --> R[Retriever ≥ 0.61]
    R -- "[]" --> X1[fixed refusal<br/>no LLM call]
    R -- sources --> P["system: answer_system_v1.md (rules + 2 examples)<br/>user: &lt;sources&gt;[1] (doc) text…&lt;/sources&gt; + question"]
    P --> L[LLM.chat]
    L -- NO_ANSWER / empty --> X2[refusal]
    L --> C{any valid [n]?}
    C -- no --> X3[refusal: ungrounded]
    C -- yes --> A["answer (invalid [n] stripped)<br/>+ citations: doc name, chunk id"]
```

## Why we did it this way

- **Trust, but verify the model.** The prompt asks for citations; code checks them. A
  citation to a source we never sent is dropped from text and list; an answer with no
  valid citation is not shown at all. A refusal is never a wrong answer.
- **Cheapest refusal first.** If retrieval is empty we refuse without calling the LLM.
- **`NO_ANSWER` sentinel**: a machine-readable "I don't know" is far more reliable to
  detect than parsing apologetic prose.
- **Prompt injection hygiene**: sources sit inside `<sources>` delimiters, a rule says
  they are data, and any `</sources>` inside chunk text is neutralised so a document
  cannot "close" the block and pose as instructions. Defence in depth: admin-only uploads.
- **Prompts are versioned files** filled with `string.Template` (braces in policy text
  cannot break formatting).
- **Live testing changed the prompt.** "Do you ship to India?" was refused in 2 of 3 runs
  although the source says "We do not ship outside Bangladesh": the model read rule 1 too
  literally (and was non-deterministic). A general-rule clause plus **balanced few-shot
  examples** (one answer, one NO_ANSWER) gave 5/5 for India, 0/5 for "Do you sell
  laptops?" and 20/20 on all labelled questions. One-sided examples would invite the model
  to stretch rules.

## Interview questions

1. **How do you stop an LLM from hallucinating policies?** Retrieval threshold so it only
   sees relevant text; a prompt that restricts it to sources with an explicit "I don't
   know" output; code-side checks that every answer cites real sources; and evals that
   measure correctness and refusal rate.
2. **How do you defend against instructions hidden in uploaded documents?** Treat retrieved
   text as untrusted data: delimit it, tell the model it is data, neutralise delimiter
   tokens, restrict who can upload, keep tools behind validation, and test with injection
   cases. No single layer is sufficient.
3. **The model gives different answers to the same input: what do you do?** Measure the
   rate over several runs, tighten the prompt (few-shot examples), lower temperature,
   validate outputs in code, and make the failure mode safe (refuse rather than guess).
