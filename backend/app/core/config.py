import base64
import binascii
from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

Environment = Literal["dev", "test", "prod"]

# base64 of "dev-only-insecure-key-do-not-use": a valid Fernet key that production rejects.
_DEV_ENCRYPTION_KEY = "ZGV2LW9ubHktaW5zZWN1cmUta2V5LWRvLW5vdC11c2U="  # noqa: S105  # gitleaks:allow (public dev-only placeholder)


class Settings(BaseSettings):
    """Application settings, read only from environment variables (or a local .env in dev)."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    env: Environment = "dev"
    app_version: str = "0.0.0-dev"

    database_url: str = "postgresql+psycopg://portfolio:portfolio_dev@localhost:5432/portfolio"

    data_encryption_key: SecretStr = SecretStr(_DEV_ENCRYPTION_KEY)
    anthropic_api_key: SecretStr | None = None
    translation_model: str = "claude-haiku-5-5"
    translation_timeout_seconds: float = Field(default=60.0, gt=0, le=600)

    session_ttl_minutes: int = Field(default=480, ge=5, le=7 * 24 * 60)
    login_rate_limit: str = "5/minute;20/hour"
    rate_limit_storage_uri: str = "memory://"

    cors_origins: list[str] = Field(
        default_factory=lambda: ["http://localhost:5173", "http://localhost:8080"]
    )

    @property
    def is_prod(self) -> bool:
        return self.env == "prod"

    @field_validator("data_encryption_key")
    @classmethod
    def _check_encryption_key_format(cls, value: SecretStr) -> SecretStr:
        try:
            raw = base64.urlsafe_b64decode(value.get_secret_value().encode())
        except (binascii.Error, ValueError) as exc:
            raise ValueError("DATA_ENCRYPTION_KEY must be url-safe base64") from exc
        if len(raw) != 32:
            raise ValueError("DATA_ENCRYPTION_KEY must decode to exactly 32 bytes")
        return value

    @model_validator(mode="after")
    def _check_production_safety(self) -> "Settings":
        if not self.is_prod:
            return self
        if self.data_encryption_key.get_secret_value() == _DEV_ENCRYPTION_KEY:
            raise ValueError("DATA_ENCRYPTION_KEY must be set in production")
        insecure = [o for o in self.cors_origins if not o.startswith("https://")]
        if insecure:
            raise ValueError(f"CORS_ORIGINS must be https in production: {insecure}")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
