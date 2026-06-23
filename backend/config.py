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

    # Recall.ai
    recall_base_url: str = "https://ap-northeast-1.recall.ai"

    # Public URL where the Trainer Stage is reachable from outside.
    # In dev this is the ngrok / cloudflare / vercel URL of the frontend.
    # Used as the output_media.camera.config.url when creating Recall bots.
    public_trainer_stage_url: str = ""

    # Bot name shown in meeting participant list
    bot_name: str = "Live Companion — AI Trainer"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]