import pytest

from app.prompts import load_prompt


def test_load_prompt_reads_versioned_file() -> None:
    assert "pong" in load_prompt("llm_check_v1")
    with pytest.raises(FileNotFoundError):
        load_prompt("does_not_exist_v1")
