import base64

import pytest
from pydantic import SecretStr, ValidationError

from app.core.config import Settings

PROD_KEY = base64.urlsafe_b64encode(b"p" * 32).decode()


def test_dev_defaults_are_accepted() -> None:
    settings = Settings(env="dev")

    assert settings.is_prod is False


def test_prod_rejects_default_encryption_key() -> None:
    with pytest.raises(ValidationError, match="DATA_ENCRYPTION_KEY must be set"):
        Settings(env="prod", cors_origins=["https://ccldias.com"])


@pytest.mark.parametrize("key", ["not base64 !!", base64.urlsafe_b64encode(b"short").decode()])
def test_rejects_malformed_encryption_key(key: str) -> None:
    with pytest.raises(ValidationError, match="DATA_ENCRYPTION_KEY"):
        Settings(env="dev", data_encryption_key=SecretStr(key))


def test_prod_rejects_non_https_cors_origin() -> None:
    with pytest.raises(ValidationError, match="must be https"):
        Settings(env="prod", data_encryption_key=SecretStr(PROD_KEY), cors_origins=["http://x.com"])


def test_prod_accepts_safe_configuration() -> None:
    settings = Settings(
        env="prod", data_encryption_key=SecretStr(PROD_KEY), cors_origins=["https://ccldias.com"]
    )

    assert settings.is_prod is True


def test_secrets_are_not_exposed_in_repr() -> None:
    settings = Settings(env="dev", data_encryption_key=SecretStr(PROD_KEY))

    assert PROD_KEY not in repr(settings)
