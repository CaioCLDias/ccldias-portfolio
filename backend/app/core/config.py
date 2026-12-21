from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

Environment = Literal["dev", "test", "prod"]

_DEV_SESSION_SECRET = "dev-only-insecure-session-secret"  # noqa: S105 - placeholder, rejected in prod


class Settings(BaseSettings):
    """Application settings, read only from environment variables (or a local .env in dev)."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    env: Environment = "dev"
    app_version: str = "0.0.0-dev"

    database_url: str = "postgresql+psycopg://portfolio:portfolio_dev@localhost:5432/portfolio"

    session_secret: SecretStr = SecretStr(_DEV_SESSION_SECRET)
    anthropic_api_key: SecretStr | None = None

    cors_origins: list[str] = Field(
        default_factory=lambda: ["http://localhost:5173", "http://localhost:8080"]
    )

    @property
    def is_prod(self) -> bool:
        return self.env == "prod"

    @model_validator(mode="after")
    def _check_production_safety(self) -> "Settings":
        if not self.is_prod:
            return self
        if self.session_secret.get_secret_value() == _DEV_SESSION_SECRET:
            raise ValueError("SESSION_SECRET must be set in production")
        if len(self.session_secret.get_secret_value()) < 32:
            raise ValueError("SESSION_SECRET must be at least 32 characters in production")
        insecure = [o for o in self.cors_origins if not o.startswith("https://")]
        if insecure:
            raise ValueError(f"CORS_ORIGINS must be https in production: {insecure}")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
