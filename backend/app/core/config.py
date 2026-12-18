"""Application settings (env vars / .env file)."""
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    DATABASE_URL: str = "sqlite:///data/gps.db"
    SECONDS_PER_GAME_DAY: int = 6
    TELEGRAM_BOT_TOKEN: str = ""
    ADMIN_API_KEY: str = "change-me"
    # Comma-separated Telegram usernames allowed to run /pause, /resume.
    ADMIN_USERNAMES: str = ""
    DEBUG: bool = True

    @property
    def is_sqlite(self) -> bool:
        return self.DATABASE_URL.startswith("sqlite")

    def admin_usernames(self) -> frozenset[str]:
        """ADMIN_USERNAMES parsed to a lowercase set (membership is case-insensitive)."""
        return frozenset(
            u.strip().lower() for u in self.ADMIN_USERNAMES.split(",") if u.strip()
        )


settings = Settings()
