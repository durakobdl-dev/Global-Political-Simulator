from app.core.config import Settings


def test_settings_defaults():
    s = Settings(SECONDS_PER_GAME_DAY=6)
    assert s.DATABASE_URL.startswith("sqlite")
    assert s.SECONDS_PER_GAME_DAY == 6
