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

from app.bot.main import status as status_cmd  # noqa: F401
from app.bot.routers import handle_pause, handle_resume, handle_status, handle_start
from app.bot.keyboards import menu_kb, status_kb
from app.bot.texts import (
    format_status,
    format_welcome,
    format_menu,
    format_help,
    format_error,
    format_country_select,
    format_news,
    _flag,
    _fmt_int,
    _delta_str,
)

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


# --- URL validation tests for /status keyboard ---

def test_status_kb_no_button_when_web_url_empty(db_session):
    """Empty GPS_WEB_URL → no Open game button."""
    kb = status_kb(web_url="")
    assert kb.inline_keyboard
    # No url buttons present
    urls = [b.url for row in kb.inline_keyboard for b in row if b.url]
    assert urls == []


def test_status_kb_button_with_valid_https_url(db_session):
    """Valid GPS_WEB_URL=https://... → inline keyboard with url button."""
    kb = status_kb(web_url="https://example.com/mini-app")
    urls = [b.url for row in kb.inline_keyboard for b in row if b.url]
    assert urls == ["https://example.com/mini-app"]


def test_status_kb_no_button_with_localhost_url(db_session):
    """localhost URL → no inline keyboard url button (not HTTPS)."""
    kb = status_kb(web_url="http://localhost:5173")
    urls = [b.url for row in kb.inline_keyboard for b in row if b.url]
    assert urls == []


# --- New: texts module tests ---

def test_format_status_has_flag_and_blocks(db_session):
    country = {"id": "US", "name": "United States", "gdp_usd": 1_000_000,
               "gdp_per_capita_usd": 1000, "inflation_pct": 2.5,
               "unemployment_pct": 4.0, "gov_budget_usd": 100_000,
               "public_debt_usd": 50_000, "reserves_usd": 25_000,
               "political_system": "democracy", "approval": 45.0,
               "corruption_index": 20.0, "tax_rate_pct": 20.0,
               "rd_share": 0.02, "population": 330_000_000,
               "food_index": 80, "health_index": 80, "education_index": 80}
    text = format_status(country=country, day=100, date_str="1991-04-10")
    assert "🇺🇸" in text
    assert "Экономика" in text
    assert "Политика" in text
    assert "Международное положение" in text
    assert "▲" in text or "▼" in text or "━" in text


def test_format_welcome_new():
    text = format_welcome(is_returning=False)
    assert "Global Political Simulator" in text
    assert "🌍" in text


def test_format_welcome_returning():
    text = format_welcome(is_returning=True, country_name="США", day=5)
    assert "США" in text
    assert "5" in text


def test_format_menu():
    text = format_menu()
    assert "Главное меню" in text


def test_format_help():
    text = format_help(seconds_per_day=6)
    assert "Помощь" in text


def test_format_error_generic():
    text = format_error("generic")
    assert "Что-то пошло не так" in text


def test_format_country_select():
    countries = [{"id": "US", "name": "United States", "political_system": "democracy",
                  "gdp_usd": 21_000_000_000_000, "population": 330_000_000}]
    text = format_country_select(countries, region_name="Мир", page=1, total_pages=1)
    assert "🗺" in text
    assert "United States" in text


def test_format_news():
    items = [{"category": "economy", "title": "Test news", "body": "Body text", "day": 10}]
    text = format_news(items, day=10, page=1, total_pages=1)
    assert "Мировые новости" in text
    assert "Test news" in text


def test_flag_emoji():
    assert _flag("US") == "🇺🇸"
    assert _flag("RU") == "🇷🇺"
    assert _flag("") == "🏳️"
    assert _flag("XX") == "🇽🇽"  # any 2-letter code produces a regional indicator


def test_fmt_int():
    assert _fmt_int(1000000) == "1 000 000"
    assert _fmt_int(0) == "0"


def test_delta_str():
    assert _delta_str(110, 100) == " ▲10.0%"
    assert _delta_str(90, 100) == " ▼10.0%"
    assert _delta_str(100, 100) == ""
    assert _delta_str(100, None) == ""


# --- New: keyboards module tests ---

def test_menu_kb_has_buttons():
    kb = menu_kb(has_country=False)
    texts = [b.text for row in kb.inline_keyboard for b in row]
    assert "🆕 Новая игра" in texts
    assert "🗞 Новости мира" in texts


def test_menu_kb_with_country():
    kb = menu_kb(has_country=True)
    texts = [b.text for row in kb.inline_keyboard for b in row]
    assert "🎮 Играть" in texts


def test_status_kb_has_refresh_and_menu():
    kb = status_kb(web_url="https://example.com")
    texts = [b.text for row in kb.inline_keyboard for b in row]
    assert "🔄 Обновить" in texts
    assert "◀️ В меню" in texts
