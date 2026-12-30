from functools import lru_cache
from typing import Literal

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: str = "development"
    app_name: str = "ProductSignal AI"
    debug: bool = False
    secret_key: str = "dev-only-secret-change-me-in-production-32chars"
    allowed_origins: str = "http://localhost:3000,http://127.0.0.1:3000"
    session_expire_hours: int = 72
    cookie_secure: bool = False
    max_upload_mb: int = 5
    rate_limit_auth_per_minute: int = 30

    # Database
    database_url: str = "sqlite:///./productsignal.db"
    embedding_dim: int = 128
    auto_create_schema: bool | None = None
    demo_public_enabled: bool | None = None

    # AI Provider
    ai_provider: Literal["demo", "openai", "local"] = "demo"
    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"
    embedding_model: str = "text-embedding-3-small"
    ai_base_url: str = ""
    ai_input_cost_per_1m: float | None = None
    ai_output_cost_per_1m: float | None = None
    ai_embedding_cost_per_1m: float | None = None

    # Pipeline config
    prompt_version: str = "v1.0.0"
    classification_max_retries: int = 2
    cluster_similarity_threshold: float = 0.42
    run_jobs_sync: bool = False

    # Langfuse (optional)
    langfuse_public_key: str = ""
    langfuse_secret_key: str = ""
    langfuse_base_url: str = "https://cloud.langfuse.com"

    # Demo account
    demo_user_email: str = "demo@productsignal.local"
    demo_user_password: str = "DemoPassword123!"

    @field_validator("database_url", mode="before")
    @classmethod
    def _normalize_postgres_url(cls, v: str) -> str:
        if isinstance(v, str):
            if v.startswith("postgres://"):
                return "postgresql+psycopg://" + v[len("postgres://") :]
            if v.startswith("postgresql://"):
                return "postgresql+psycopg://" + v[len("postgresql://") :]
        return v

    @field_validator("ai_input_cost_per_1m", "ai_output_cost_per_1m", "ai_embedding_cost_per_1m", mode="before")
    @classmethod
    def _empty_str_to_none(cls, v):
        if v == "" or v is None:
            return None
        return float(v)

    @property
    def is_production(self) -> bool:
        return self.app_env.lower() == "production"

    @property
    def should_auto_create_schema(self) -> bool:
        if self.auto_create_schema is not None:
            return self.auto_create_schema
        return not self.is_production

    @property
    def is_demo_public_enabled(self) -> bool:
        if self.demo_public_enabled is not None:
            return self.demo_public_enabled
        return not self.is_production

    def validate_production_settings(self) -> None:
        """Fail fast on insecure settings when APP_ENV=production."""
        if not self.is_production:
            return
        issues: list[str] = []
        if self.secret_key.startswith("dev-only") or len(self.secret_key) < 32:
            issues.append("SECRET_KEY must be a random string of at least 32 characters.")
        if not self.cookie_secure:
            issues.append("COOKIE_SECURE must be true in production (HTTPS).")
        if self.database_url.startswith("sqlite"):
            issues.append("Production DATABASE_URL must use PostgreSQL, not SQLite.")
        origins = self.cors_origins
        if not origins or any("*" in o or "localhost" in o or "127.0.0.1" in o for o in origins):
            issues.append("ALLOWED_ORIGINS must list explicit HTTPS production origins (no wildcard/localhost).")
        if issues:
            raise RuntimeError("Insecure production configuration: " + " | ".join(issues))

    @property
    def cors_origins(self) -> list[str]:
        return [o.strip() for o in self.allowed_origins.split(",") if o.strip()]

    @property
    def is_postgres(self) -> bool:
        return self.database_url.startswith("postgresql")

    @property
    def langfuse_enabled(self) -> bool:
        return bool(self.langfuse_public_key and self.langfuse_secret_key)

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024

    @property
    def active_model_name(self) -> str:
        if self.ai_provider == "demo":
            return "demo-deterministic-v1"
        return self.openai_model

    @property
    def active_embedding_model_name(self) -> str:
        if self.ai_provider == "demo":
            return f"demo-hash-embed-{self.embedding_dim}d"
        return self.embedding_model


@lru_cache
def get_settings() -> Settings:
    return Settings()
