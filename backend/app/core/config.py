"""Application settings (env vars / .env file)."""
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    DATABASE_URL: str = "sqlite:///data/gps.db"
    SECONDS_PER_GAME_DAY: int = 6
    TELEGRAM_BOT_TOKEN: str = ""
    # BOT_TOKEN is the Render/Neon env name; both spellings work.
    BOT_TOKEN: str = ""
    ADMIN_API_KEY: str = "change-me"
    # Comma-separated Telegram usernames allowed to run /pause, /resume.
    ADMIN_USERNAMES: str = ""
    DEBUG: bool = True
    # Port uvicorn binds to — Render injects its own PORT; locally 8000.
    PORT: int = 8000

    @property
    def is_sqlite(self) -> bool:
        return self.DATABASE_URL.startswith("sqlite")

    @property
    def bot_token(self) -> str:
        """The Telegram token under either spelling (TELEGRAM_BOT_TOKEN
        or the shorter BOT_TOKEN used by Render)."""
        return self.TELEGRAM_BOT_TOKEN or self.BOT_TOKEN

    @property
    def self_api_url(self) -> str:
        """Base URL this process exposes its own API on.

        Render injects PORT via env; locally defaults to 8000. The bot
        handlers call /api/sim etc. against this same address, so the
        bot's URL always matches the web server's listening address.
        """
        return f"http://127.0.0.1:{self.PORT}"

    def admin_usernames(self) -> frozenset[str]:
        """ADMIN_USERNAMES parsed to a lowercase set (membership is case-insensitive)."""
        return frozenset(
            u.strip().lower() for u in self.ADMIN_USERNAMES.split(",") if u.strip()
        )


settings = Settings()
