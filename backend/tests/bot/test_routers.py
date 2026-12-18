"""Pin tests for the Telegram bot command handlers (plan phase 16).

Handlers are pure (update-ish, db session) -> text so they test without
aiogram or a live API server.
"""
import asyncio
from types import SimpleNamespace

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
import uuid

import app.models  # noqa: F401  (register every table on Base.metadata)
from app.database.db import Base
from app.models.country import Country
from app.models.admin import get_sim_state
from datetime import date

from app.bot.main import status
from app.bot.routers import handle_pause, handle_resume, handle_status, handle_start

START_DATE_TEXT = "1991-01-01"


@pytest.fixture
def db_session():
    """Create an in-memory SQLite database for each test."""
    name = f"gpstest-{uuid.uuid4().hex}"
    engine = create_engine(
        f"sqlite:///file:{name}?mode=memory&cache=shared&uri=True",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    session = sessionmaker(bind=engine, expire_on_commit=False)()

    # Seed initial data
    get_sim_state(session)  # Ensure SimState exists
    session.add(Country(
        id="US", name="United States", iso_a3="USA", population=330_000_000,
        gdp_usd=21_000_000_000_000, gdp_per_capita_usd=63_636,
        gov_budget_usd=5_000_000_000_000, public_debt_usd=28_000_000_000_000,
        reserves_usd=1_000_000_000_000, inflation_pct=2.0, unemployment_pct=3.5,
        political_system="democracy", currency_code="USD", capital="Washington",
        food_index=80, health_index=80, education_index=80, corruption_index=20,
        approval=45.0, tax_rate_pct=20.0, rd_share=0.02, confidence_level=0.5,
        is_player=True
    ))
    session.add(Country(
        id="RU", name="Russia", iso_a3="RUS", population=144_000_000,
        gdp_usd=1_500_000_000_000, gdp_per_capita_usd=10_416,
        gov_budget_usd=300_000_000_000, public_debt_usd=200_000_000_000,
        reserves_usd=500_000_000_000, inflation_pct=4.0, unemployment_pct=5.0,
        political_system="authoritarian", currency_code="RUB", capital="Moscow",
        food_index=70, health_index=65, education_index=75, corruption_index=45,
        approval=60.0, tax_rate_pct=15.0, rd_share=0.01, confidence_level=0.5,
        is_player=False
    ))
    session.commit()

    yield session
    session.close()


@pytest.fixture
def fake_update():
    def _mk(user=1, is_admin=False):
        return SimpleNamespace(user=user, is_admin=is_admin)

    return _mk


def make_message():
    return SimpleNamespace(
        from_user=SimpleNamespace(id=1),
        text="/status",
    )


def make_answer():
    captured = {}

    async def _answer(text, reply_markup=None):
        captured["text"] = text
        captured["reply_markup"] = reply_markup
        return SimpleNamespace(message_id=1)

    return _answer, captured


def test_start_handler(db_session):
    text = handle_start(SimpleNamespace(user=1), db_session)
    assert "Hi, user 1!" in text


def test_status_handler_formats_world(db_session):
    text = handle_status(SimpleNamespace(user=1), db_session)
    assert "Day" in text and "1991" in text


def test_status_includes_player_country(db_session):
    text = handle_status(SimpleNamespace(user=1), db_session)
    assert "1991" in text
    assert "United States" in text


def test_pause_rejects_non_admin(fake_update, db_session):
    out = handle_pause(fake_update(user=999, is_admin=False), db_session)
    assert "admin" in out.lower()


def test_pause_admin_posts_with_key(fake_update, db_session):
    out = handle_pause(fake_update(user=1, is_admin=True), db_session)
    assert "Paused" in out


def test_resume_admin_posts(fake_update, db_session):
    out = handle_resume(fake_update(user=1, is_admin=True), db_session)
    assert "Resumed" in out


def test_resume_rejects_non_admin(fake_update, db_session):
    out = handle_resume(fake_update(user=42, is_admin=False), db_session)
    assert "admin" in out.lower()


# --- URL validation tests for /status inline button ---

def test_status_no_button_when_gps_web_url_is_empty(monkeypatch, db_session):
    """Empty GPS_WEB_URL → no inline keyboard button."""
    monkeypatch.setenv("GPS_WEB_URL", "")
    msg = make_message()
    answer, captured = make_answer()
    msg.answer = answer
    asyncio.run(status(msg, None))
    assert captured["reply_markup"] is None


def test_status_button_with_valid_https_url(monkeypatch, db_session):
    """Valid GPS_WEB_URL=https://... → inline keyboard with button."""
    monkeypatch.setenv("GPS_WEB_URL", "https://example.com/mini-app")
    msg = make_message()
    answer, captured = make_answer()
    msg.answer = answer
    asyncio.run(status(msg, None))
    assert captured["reply_markup"] is not None


def test_status_button_with_localhost_url_no_button(monkeypatch, db_session):
    """localhost URL → no inline keyboard button (not HTTPS)."""
    monkeypatch.setenv("GPS_WEB_URL", "http://localhost:5173")
    msg = make_message()
    answer, captured = make_answer()
    msg.answer = answer
    asyncio.run(status(msg, None))
    assert captured["reply_markup"] is None
