class LLMError(Exception):
    """Base error for any LLM provider failure."""


class LLMHTTPError(LLMError):
    def __init__(
        self, status_code: int, message: str = "", retry_after: float | None = None
    ) -> None:
        super().__init__(f"LLM provider returned HTTP {status_code}: {message}"[:300])
        self.status_code = status_code
        self.retry_after = retry_after  # seconds, from the Retry-After header if present

    @property
    def retryable(self) -> bool:
        # 429 = rate limited, 5xx = provider fault. 4xx otherwise = our bug: retrying wastes quota.
        return self.status_code == 429 or self.status_code >= 500


class LLMResponseError(LLMError):
    """The provider answered, but the payload is not what we expected (e.g. invalid JSON)."""
