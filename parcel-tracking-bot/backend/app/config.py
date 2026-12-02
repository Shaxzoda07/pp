"""Sozlamalar: barcha sirlar faqat .env / muhit o'zgaruvchilaridan o'qiladi."""
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    BOT_TOKEN: str = ""
    ADMIN_GROUP_ID: int = 0
    COURIER_GROUP_ID: int = 0
    DATABASE_URL: str = "sqlite+aiosqlite:///./parcel.db"
    WEB_ORIGINS: str = "http://localhost:5173"
    WEB_ORIGIN_REGEX: str = ""
    STUCK_HOURS: int = 48

    @property
    def origins(self) -> list[str]:
        return [o.strip() for o in self.WEB_ORIGINS.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
