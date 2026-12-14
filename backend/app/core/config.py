from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    DATABASE_URL: str = "sqlite:///data/gps.db"
    SECONDS_PER_GAME_DAY: int = 6
    TELEGRAM_BOT_TOKEN: str = ""
    ADMIN_API_KEY: str = "change-me"
    DEBUG: bool = True

    @property
    def is_sqlite(self) -> bool:
        return self.DATABASE_URL.startswith("sqlite")


settings = Settings()
