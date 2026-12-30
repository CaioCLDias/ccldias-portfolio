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

    chat_model: str = "claude-haiku-5-5"
    chat_max_tokens: int = Field(default=700, ge=100, le=4000)
    chat_timeout_seconds: float = Field(default=30.0, gt=0, le=120)
    chat_tool_rounds: int = Field(default=2, ge=0, le=5)
    chat_rate_limit: str = "10/hour"
    chat_global_rate_limit: str = "100/day"
    chat_feedback_rate_limit: str = "60/hour"
    site_url: str = "http://localhost:5173"

    # Cloudflare R2 (S3 API). Without the keys, image uploads are disabled, not broken.
    r2_endpoint_url: str | None = None
    r2_access_key_id: SecretStr | None = None
    r2_secret_access_key: SecretStr | None = None
    r2_bucket: str = "ccldias-media"
    media_public_base_url: str = "https://cdn.ccldias.com"

    session_ttl_minutes: int = Field(default=480, ge=5, le=7 * 24 * 60)
    login_rate_limit: str = "5/minute;20/hour"
    rate_limit_storage_uri: str = "memory://"
    # Header with the visitor's IP set by the proxy in front of the cluster; empty = TCP peer.
    client_ip_header: str | None = None

    cors_origins: list[str] = Field(
        default_factory=lambda: ["http://localhost:5173", "http://localhost:8080"]
    )

    @property
    def is_prod(self) -> bool:
        return self.env == "prod"

    @field_validator(
        "anthropic_api_key",
        "r2_access_key_id",
        "r2_secret_access_key",
        "r2_endpoint_url",
        mode="before",
    )
    @classmethod
    def _blank_key_means_none(cls, value: object) -> object:
        return None if isinstance(value, str) and not value.strip() else value

    @field_validator("data_encryption_key", mode="before")
    @classmethod
    def _blank_key_means_default(cls, value: object) -> object:
        """An empty DATA_ENCRYPTION_KEY= line keeps the dev key; production rejects it below."""
        blank = isinstance(value, str) and not value.strip()
        return _DEV_ENCRYPTION_KEY if blank else value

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
        if not self.site_url.startswith("https://"):
            raise ValueError("SITE_URL must be https in production")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
