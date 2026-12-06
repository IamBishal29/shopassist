import pytest
from pydantic import SecretStr, ValidationError

from app.core.config import DEFAULT_ADMIN_KEY, Settings


@pytest.mark.parametrize("weak", [DEFAULT_ADMIN_KEY, ""])
def test_production_refuses_a_default_or_empty_admin_key(weak: str) -> None:
    with pytest.raises(ValidationError, match="ADMIN_KEY"):
        Settings(app_env="production", admin_key=SecretStr(weak))


def test_production_accepts_a_real_admin_key_and_local_allows_the_default() -> None:
    Settings(app_env="production", admin_key=SecretStr("a-real-secret"))
    Settings(app_env="local", admin_key=SecretStr(DEFAULT_ADMIN_KEY))
