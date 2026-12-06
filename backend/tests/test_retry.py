import pytest

from app.llm.retry import backoff_delay


@pytest.mark.parametrize(
    ("attempt", "ceiling"), [(0, 0.5), (1, 1.0), (2, 2.0), (3, 4.0), (10, 8.0)]
)
def test_backoff_grows_exponentially_and_is_capped(attempt: int, ceiling: float) -> None:
    assert backoff_delay(attempt, rand=lambda: 1.0) == ceiling
    assert backoff_delay(attempt, rand=lambda: 0.0) == 0.0  # full jitter: anywhere in [0, ceiling]
