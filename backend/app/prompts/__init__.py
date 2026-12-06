"""Prompts live in versioned files (`<name>_v<N>.md`) so changes are reviewed like code."""

from functools import cache
from pathlib import Path

PROMPTS_DIR = Path(__file__).parent


@cache
def load_prompt(name: str) -> str:
    """Load e.g. `load_prompt("llm_check_v1")` -> contents of llm_check_v1.md."""
    path = PROMPTS_DIR / f"{name}.md"
    if not path.is_file():
        raise FileNotFoundError(f"prompt not found: {path.name}")
    return path.read_text(encoding="utf-8").strip()
