from __future__ import annotations

from functools import lru_cache
from typing import Optional

from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application configuration loaded from environment variables or .env file."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    bot_token: str = Field(default="TEST_TOKEN", alias="BOT_TOKEN")
    database_url: str = Field(
        default="sqlite+aiosqlite:///./game_hub.db",
        alias="DATABASE_URL",
    )
    redis_url: Optional[str] = Field(default=None, alias="REDIS_URL")

    llm_api_key: Optional[str] = Field(default=None, alias="LLM_API_KEY")
    llm_base_url: str = Field(
        default="https://api.openai.com/v1",
        alias="LLM_BASE_URL",
    )
    llm_model: str = Field(default="gpt-4o-mini", alias="LLM_MODEL")

    log_level: str = Field(default="INFO", alias="LOG_LEVEL")
    lobby_timeout_seconds: int = Field(default=180, alias="LOBBY_TIMEOUT_SECONDS")
    throttle_rate_seconds: float = Field(default=0.5, alias="THROTTLE_RATE_SECONDS")

    webapp_enabled: bool = Field(default=True, alias="WEBAPP_ENABLED")
    webapp_host: str = Field(default="0.0.0.0", alias="WEBAPP_HOST")
    webapp_port: int = Field(
        default=8080,
        validation_alias=AliasChoices("WEBAPP_PORT", "PORT"),
    )
    webapp_url: Optional[str] = Field(default=None, alias="WEBAPP_URL")
    webapp_short_name: Optional[str] = Field(default=None, alias="WEBAPP_SHORT_NAME")
    admin_ids_raw: str = Field(default="", alias="ADMIN_IDS")

    def get_admin_ids(self) -> set[int]:
        """Parse comma-separated Telegram admin user IDs from ADMIN_IDS."""
        ids: set[int] = set()
        for part in self.admin_ids_raw.split(","):
            s = part.strip()
            if s.lstrip("-").isdigit():
                ids.add(int(s))
        return ids


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached application settings instance."""
    return Settings()


def build_miniapp_url(bot_username: str, chat_id: int) -> Optional[str]:
    """
    Build the Mini App link for group inline buttons.
    - If WEBAPP_SHORT_NAME is set (and not 'main'), uses t.me/{bot}/{short_name}?startapp={chat_id}.
    - Otherwise, if WEBAPP_URL and bot_username are set, uses the Main Mini App link
      t.me/{bot}?startapp={chat_id} configured via @BotFather -> Configure Mini App!
    """
    settings = get_settings()
    if settings.webapp_short_name and settings.webapp_short_name.lower() != "main" and bot_username:
        return f"https://t.me/{bot_username}/{settings.webapp_short_name}?startapp={chat_id}"
    if settings.webapp_url and bot_username:
        return f"https://t.me/{bot_username}?startapp={chat_id}"
    if settings.webapp_url:
        sep = "&" if "?" in settings.webapp_url else "?"
        return f"{settings.webapp_url}{sep}chat_id={chat_id}"
    return None
