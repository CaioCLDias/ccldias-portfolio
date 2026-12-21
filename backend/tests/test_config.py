import pytest
from pydantic import ValidationError

from app.core.config import Settings


def test_dev_defaults_are_accepted() -> None:
    settings = Settings(env="dev")

    assert settings.is_prod is False


def test_prod_rejects_default_session_secret() -> None:
    with pytest.raises(ValidationError, match="SESSION_SECRET must be set"):
        Settings(env="prod", cors_origins=["https://ccldias.com"])


def test_prod_rejects_short_session_secret() -> None:
    with pytest.raises(ValidationError, match="at least 32 characters"):
        Settings(env="prod", session_secret="short", cors_origins=["https://ccldias.com"])


def test_prod_rejects_non_https_cors_origin() -> None:
    with pytest.raises(ValidationError, match="must be https"):
        Settings(env="prod", session_secret="x" * 32, cors_origins=["http://ccldias.com"])


def test_secrets_are_not_exposed_in_repr() -> None:
    settings = Settings(env="dev", session_secret="super-secret-value-123")

    assert "super-secret-value-123" not in repr(settings)
