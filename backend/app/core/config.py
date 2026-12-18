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
    app_timezone: str = "Asia/Kolkata"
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

    planner_backend: str = "fake"  # "fake" or "ai"
    plan_max_concurrent_runs: int = 3
    plan_max_active_per_user: int = 2
    plan_run_timeout_seconds: float = 180.0
    plan_generate_rate_limit_per_minute: int = 5
    plan_stale_after_minutes: int = 10
    plan_max_versions: int = 20
    fake_planner_step_delay_seconds: float = 0.6

    openai_api_key: str = ""
    openai_model: str = "gpt-6-luna"  # gpt-4o-mini works until 14 Jan 2027
    openai_reasoning_effort: str = "low"  # used only if model supports it
    openai_timeout_seconds: float = 45.0
    openai_max_output_tokens: int = 4000
    ai_max_llm_calls_per_plan: int = 4  # understand + build + 1 repair + 1 spare
    ai_max_days: int = 7
    ai_max_candidates: int = 60

    osrm_base_url: str = "https://router.project-osrm.org"
    osrm_profile: str = "driving"
    open_meteo_base_url: str = "https://api.open-meteo.com"
    outbound_user_agent: str = "Travio/0.1 (student project)"

    duffel_api_key: str = ""  # Test mode tokens start with "duffel_test_"
    duffel_base_url: str = "https://api.duffel.com"
    duffel_version: str = "v2"
    duffel_timeout_seconds: float = 20.0
    duffel_supplier_timeout_ms: int = 12000
    duffel_allow_live: bool = False
    flight_search_rate_limit_per_minute: int = 15

    fx_base_url: str = "https://api.frankfurter.dev"
    fx_cache_hours: int = 12
    fx_stale_days: int = 7
    fx_timeout_seconds: float = 6.0

    max_saved_places_per_user: int = 500

    invite_default_days: int = 7
    invite_max_active_per_trip: int = 20
    invite_rate_limit_per_minute: int = 20

    comment_max_chars: int = 1000
    comments_per_minute: int = 10
    votes_per_minute: int = 60
    comment_page_size: int = 100
    share_rate_limit_per_minute: int = 60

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
