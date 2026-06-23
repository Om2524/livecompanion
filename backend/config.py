"""Application configuration loaded from environment variables."""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Loaded once at startup from .env / environment."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # API keys
    openai_api_key: str
    browser_use_api_key: str
    recall_api_key: str = ""

    # Models
    openai_realtime_model: str = "gpt-realtime-2"
    openai_planner_strong_model: str = "gpt-4.1"
    openai_planner_fast_model: str = "gpt-4.1-mini"
    browser_use_model: str = "gpt-5.4-mini"

    # Server
    backend_host: str = "127.0.0.1"
    backend_port: int = 8000
    frontend_url: str = "http://localhost:3000"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]