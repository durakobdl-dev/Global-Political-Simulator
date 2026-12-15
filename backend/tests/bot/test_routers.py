"""Pin tests for the Telegram bot command handlers (plan phase 16).

Handlers are pure (update-ish, http client) -> text so they test without
aiogram or a live API server.
"""
from types import SimpleNamespace

import pytest

from app.bot.routers import handle_pause, handle_resume, handle_status

START_DATE_TEXT = "1991-01-01"


class FakeResponse:
    def __init__(self, payload, status_code=200):
        self._payload = payload
        self.status_code = status_code

    def json(self):
        return self._payload


class FakeClient:
    """Mimics the sync httpx.Client surface the handlers use."""

    def __init__(self, sim=None, world=None):
        self.sim = sim if sim is not None else {"day": 0, "paused": False}
        self.world = world if world is not None else []
        self.posts = []

    def get(self, path):
        if path == "/api/sim":
            return FakeResponse(self.sim)
        if path == "/api/world":
            return FakeResponse(self.world)
        raise AssertionError(f"unexpected GET {path}")

    def post(self, path, headers=None, **kwargs):
        self.posts.append((path, headers))
        payload = {"paused": not self.sim["paused"]} if "pause" in path else self.sim
        return FakeResponse(payload)


@pytest.fixture
def fake_update():
    def _mk(user=1, is_admin=False):
        return SimpleNamespace(user=user, is_admin=is_admin)

    return _mk


@pytest.fixture
def client_api():
    return FakeClient()


def test_status_handler_formats_world(client_api):
    text = handle_status(SimpleNamespace(user=1), client_api)
    assert "Day" in text and "1991" in text


def test_status_includes_player_country(client_api):
    client = FakeClient(
        sim={"day": 3, "paused": True},
        world=[
            {
                "id": "US", "name": "United States", "is_player": True,
                "gdp_usd": 8_000_000_000_000, "approval": 47.0,
            }
        ],
    )
    text = handle_status(SimpleNamespace(user=1), client)
    assert "1991" in text
    assert "Day 3" in text
    assert "United States" in text


def test_pause_rejects_non_admin(fake_update, client_api):
    out = handle_pause(fake_update(user=999, is_admin=False), client_api)
    assert "admin" in out.lower()
    assert client_api.posts == []


def test_pause_admin_posts_with_key(fake_update, client_api):
    out = handle_pause(fake_update(user=1, is_admin=True), client_api)
    assert "Paused" in out
    path, headers = client_api.posts[0]
    assert path == "/api/admin/simulation/pause"
    assert "X-Admin-Key" in headers


def test_resume_admin_posts(fake_update, client_api):
    out = handle_resume(fake_update(user=1, is_admin=True), client_api)
    assert "Resumed" in out
    assert client_api.posts[0][0] == "/api/admin/simulation/resume"


def test_resume_rejects_non_admin(fake_update, client_api):
    out = handle_resume(fake_update(user=42, is_admin=False), client_api)
    assert "admin" in out.lower()
