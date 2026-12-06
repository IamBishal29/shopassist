---
name: next-task
description: Pick up the next ShopAssist backlog issue and take it through plan, build, test, pull request and a learning note.
---

1. Read PROGRESS.md.
   - A branch is in progress: switch to it and resume from "Next step".
   - Otherwise: `git switch main && git pull`, then pick the lowest-numbered open issue
     in the current milestone. Tell me in one line which issue and why.
2. Explain the concept first, as if to a student, with a real-world analogy and a tiny
   diagram. Then plan in under 10 lines: files to touch, approach, and the failure mode
   it protects against (hallucination, prompt injection, rate limits, cost...). If there
   is a real decision (see CLAUDE.md "When to ask me"), ask with AskUserQuestion.
3. Create the branch, implement in small commits, add or update tests (with
   FakeLLMClient; no real LLM calls in tests).
4. Run until all pass: in `backend/` `uv run ruff check .`, `uv run ruff format --check .`,
   `uv run mypy app`, `uv run pytest`; in `frontend/` lint, typecheck, test, build when
   it changed. Start Postgres with `docker compose up -d db` when needed.
5. While implementing, explain each meaningful step in chat in 2-4 lines (the why, not
   the syntax).
6. Write `docs/learning/NN-topic.md` and commit it on the same branch.
7. Push and open the PR (Closes #n, summary, screenshots for UI, how to test).
8. Update PROGRESS.md, commit, push.
9. Finish with: the PR link, a 5-line concept summary, the interview questions this
   issue prepares me for, and what to check in "Files changed" before merging.
