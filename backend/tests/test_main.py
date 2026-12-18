"""Single-process web app: /health DB probe + embedded bot polling."""
import asyncio
import os
from types import SimpleNamespace

from app.core.config import Settings, settings
from app.database.db import Base


def test_admin_usernames_parser():
    s = Settings(ADMIN_USERNAMES="  a , B ,,c ")
    assert s.admin_usernames() == frozenset({"a", "b", "c"})


def test_admin_usernames_empty():
    assert Settings().admin_usernames() == frozenset()


def test_self_api_url_default_8000():
    """Without PORT env, the bot's API base is 127.0.0.1:8000 — matches
    uvicorn's default in main()."""
    s = Settings()
    assert s.PORT == 8000
    assert s.self_api_url == "http://127.0.0.1:8000"


def test_self_api_url_reads_port_env(monkeypatch):
    """Render injects PORT (e.g. 10000); the bot and uvicorn must agree
    on the same address — the previous /status bug was the fixed
    localhost:8000 in GPS_API_BASE."""
    monkeypatch.setenv("PORT", "10000")
    s = Settings()
    assert s.PORT == 10000
    assert s.self_api_url == "http://127.0.0.1:10000"


def test_uvicorn_uses_settings_port(monkeypatch):
    """main() must read PORT from settings, not hardcode 8000."""
    from app.main import main

    monkeypatch.setenv("PORT", "10000")
    monkeypatch.setattr("app.core.config.settings.PORT", 10000)
    captured = {}

    def _fake_uvicorn(app, host, port, log_level):
        captured["host"] = host
        captured["port"] = port

    import app.main as m

    monkeypatch.setattr("uvicorn.run", _fake_uvicorn)
    m.main()
    assert captured["port"] == 10000
    assert captured["host"] == "0.0.0.0"


def test_health_ok(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


def test_health_503_when_db_down(client, monkeypatch):
    import app.main as main_mod

    class _BrokenEngine:
        def connect(self):
            raise RuntimeError("db down")

    monkeypatch.setattr(main_mod, "engine", _BrokenEngine())
    r = client.get("/health")
    assert r.status_code == 503
    assert r.json()["status"] == "db-error"


class _FakeDP:
    def __init__(self, state):
        self.state = state

    async def start_polling(self, bot):
        self.state["polling"] = True
        await asyncio.Event().wait()  # runs until the task is cancelled


class _FakeBot:
    def __init__(self, state):
        self.state = state

        class _Session:
            def __init__(self, st):
                self._st = st

            async def close(self):
                self._st["closed"] = True

        self.session = _Session(state)


def test_bot_starts_and_stops_in_web_process(monkeypatch):
    """start_bot must schedule polling on the caller's event loop and
    stop_bot must cancel it — the Render single-process contract."""
    import app.bot.main as bm

    state = {}
    monkeypatch.setattr(settings, "TELEGRAM_BOT_TOKEN", "123:fake-token")
    monkeypatch.setattr(
        bm, "_build", lambda token: (_FakeDP(state), _FakeBot(state))
    )

    async def scenario():
        task = bm.start_bot()
        assert isinstance(task, asyncio.Task)
        await asyncio.sleep(0)  # let the polling coroutine get going
        assert state["polling"] is True
        await bm.stop_bot()
        assert state["closed"] is True
        await asyncio.sleep(0)

    asyncio.run(scenario())
    # stop_bot is idempotent: a second call is a clean no-op.
    asyncio.run(bm.stop_bot())


def test_bot_disabled_without_token(monkeypatch):
    import app.bot.main as bm

    monkeypatch.setattr(settings, "TELEGRAM_BOT_TOKEN", "")

    async def scenario():
        assert bm.start_bot() is None
        await bm.stop_bot()  # no task — must not raise

    asyncio.run(scenario())


def test_is_admin_by_username(monkeypatch):
    from app.bot.middlewares import is_admin

    monkeypatch.setattr(settings, "ADMIN_USERNAMES", " Boss , other")

    def msg(username=None, no_user=False):
        user = None if no_user else SimpleNamespace(id=7, username=username)
        return SimpleNamespace(from_user=user)

    assert is_admin(msg("boss")) is True      # case-insensitive
    assert is_admin(msg("other")) is True
    assert is_admin(msg("outsider")) is False
    assert is_admin(msg(no_user=True)) is False
