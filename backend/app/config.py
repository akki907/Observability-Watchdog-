"""Application configuration via environment variables."""

from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Centralized application settings."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    database_url: str = "sqlite:///./watchdog.db"
    log_level: str = "INFO"

    anomaly_zscore_threshold: float = 2.5
    anomaly_window_seconds: int = 300
    ewma_span: int = 10

    alert_error_rate_pct: float = 10.0
    alert_latency_ms: float = 2000.0

    webhook_url: str = "http://localhost:8000/api/v1/webhook/mock"
    api_host: str = "0.0.0.0"
    api_port: int = 8000
    api_base_url: str = "http://localhost:8000"

    google_api_key: str | None = Field(default=None, validation_alias="GOOGLE_API_KEY")
    gemini_api_key: str | None = Field(default=None, validation_alias="GEMINI_API_KEY")
    gemini_model: str = "gemini-flash-latest"
    agent_enabled: bool = True
    agent_max_iterations: int = 5

    @property
    def resolved_gemini_api_key(self) -> str | None:
        """Return Gemini API key from GOOGLE_API_KEY or GEMINI_API_KEY."""
        return self.google_api_key or self.gemini_api_key


@lru_cache
def get_settings() -> Settings:
    """Return cached settings instance."""
    return Settings()
