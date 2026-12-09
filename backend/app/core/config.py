"""
Application configuration loaded from environment variables.
All secrets and tunable settings live here so they never appear in source code.
"""

from functools import lru_cache
from pathlib import Path
from typing import Optional

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(Path(__file__).resolve().parents[2] / ".env"),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_env: str = "development"
    database_url: str = "sqlite:///./sentiment.db"
    news_provider: str = "demo"  # "demo" | "newsapi" | "rss"
    news_api_key: Optional[str] = None
    model_name: str = "ProsusAI/finbert"
    use_finbert: bool = True  # False => always use the built-in lexicon scorer
    frontend_origin: str = "http://127.0.0.1:5500"
    log_level: str = "INFO"
    max_articles_per_fetch: int = 30
    request_timeout_seconds: int = 15
    # Auth
    secret_key: str = "change-me-in-production-use-a-long-random-string-32chars+"
    access_token_expire_minutes: int = 1440  # 24 hours
    allow_registration: bool = True


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings instance."""
    return Settings()
