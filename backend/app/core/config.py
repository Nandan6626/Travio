from functools import lru_cache
from pathlib import Path
from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

ENV_PATH = Path(__file__).resolve().parents[2] / ".env"
DEFAULT_SQLITE_URL = "sqlite+aiosqlite:///./travio_dev.db"


class Settings(BaseSettings):
    """Application settings loaded from environment variables or backend/.env."""

    app_name: str = "Travio API"
    environment: str = "development"
    log_level: str = "INFO"
    cors_origins: list[str] = ["http://localhost:3000", "http://127.0.0.1:3000"]

    database_url: str = DEFAULT_SQLITE_URL
    db_echo: bool = False
    db_pool_size: int = 5
    db_max_overflow: int = 5

    supabase_url: str = ""
    supabase_jwt_audience: str = "authenticated"
    supabase_jwt_algorithms: list[str] = ["ES256", "RS256"]
    supabase_jwt_secret: str = ""  # Legacy HS256 projects only; leave empty otherwise

    geoapify_api_key: str = ""  # Server key only; never sent to browser
    geoapify_base_url: str = "https://api.geoapify.com"
    geoapify_timeout_seconds: float = 8.0
    places_cache_ttl_seconds: int = 900
    geocode_cache_ttl_seconds: int = 86400
    places_rate_limit_per_minute: int = 30

    @property
    def jwks_url(self) -> str:
        base = self.supabase_url.strip().rstrip("/")
        return f"{base}/auth/v1/.well-known/jwks.json" if base else ""

    @property
    def issuer(self) -> str:
        base = self.supabase_url.strip().rstrip("/")
        return f"{base}/auth/v1" if base else ""

    @field_validator("database_url", mode="before")
    @classmethod
    def normalize_database_url(cls, value: str | None) -> str:
        """Normalize Postgres schemes to asyncpg and fall back to SQLite when empty."""
        if value is None or not str(value).strip():
            return DEFAULT_SQLITE_URL
        url = str(value).strip()
        if url.startswith("postgres://"):
            return "postgresql+asyncpg://" + url[len("postgres://"):]
        if url.startswith("postgresql://"):
            return "postgresql+asyncpg://" + url[len("postgresql://"):]
        return url

    model_config = SettingsConfigDict(
        env_file=ENV_PATH if ENV_PATH.exists() else ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings instance."""
    return Settings()
