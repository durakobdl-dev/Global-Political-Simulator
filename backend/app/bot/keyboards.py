"""Inline keyboards for the Telegram bot.

All keyboards are built with aiogram 3's InlineKeyboardMarkup/InlineKeyboardButton.
Callback data follows the pattern: <action>:<param1>:<param2>... (max 64 bytes).
"""
from __future__ import annotations

from typing import Optional

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder

from app.bot.texts import (
    BTN_BACK,
    BTN_DETAILS,
    BTN_HELP,
    BTN_MY_COUNTRY,
    BTN_NEWS,
    BTN_NEW_GAME,
    BTN_NEXT,
    BTN_OPEN_MAP,
    BTN_PLAY,
    BTN_REFRESH,
    BTN_SELECT_COUNTRY,
    BTN_TO_MENU,
)


# ──────────────────────────────────────────────────────────────────────
# Callback data constants
# ──────────────────────────────────────────────────────────────────────

CB_MENU = "menu"
CB_PLAY = "play"
CB_NEW_GAME = "new_game"
CB_MY_COUNTRY = "my_country"
CB_NEWS = "news"
CB_HELP = "help"
CB_REFRESH = "refresh"
CB_COUNTRY_SELECT = "cs"
CB_COUNTRY_PAGE = "cp"
CB_NEWS_PAGE = "np"
CB_NEWS_DETAILS = "nd"
CB_COUNTRY_PICK = "pick"


# ──────────────────────────────────────────────────────────────────────
# Keyboard builders
# ──────────────────────────────────────────────────────────────────────

def menu_kb(has_country: bool = False) -> InlineKeyboardMarkup:
    """Main menu keyboard — /start and /menu."""
    kb = InlineKeyboardBuilder()
    if has_country:
        kb.button(text=BTN_PLAY, callback_data=CB_PLAY)
    else:
        kb.button(text=BTN_NEW_GAME, callback_data=CB_NEW_GAME)
    kb.button(text=BTN_MY_COUNTRY, callback_data=CB_MY_COUNTRY)
    kb.button(text=BTN_NEWS, callback_data=CB_NEWS)
    kb.button(text=BTN_HELP, callback_data=CB_HELP)
    kb.adjust(1)  # one button per row
    return kb.as_markup()


def status_kb(web_url: Optional[str] = None) -> InlineKeyboardMarkup:
    """Keyboard for /status message (country dashboard)."""
    kb = InlineKeyboardBuilder()
    kb.button(text=BTN_REFRESH, callback_data=CB_REFRESH)
    if web_url and web_url.startswith("https://"):
        kb.button(text=BTN_OPEN_MAP, url=web_url)
    kb.button(text=BTN_TO_MENU, callback_data=CB_MENU)
    kb.adjust(2, 1)
    return kb.as_markup()


def country_select_kb(
    region: str,
    page: int,
    total_pages: int,
    countries: list[dict],
) -> InlineKeyboardMarkup:
    """Keyboard for country selection by region with pagination."""
    kb = InlineKeyboardBuilder()

    # Country buttons (max 10 per page)
    for c in countries:
        country_id = c.get("id", "")
        flag = _flag(country_id)
        name = c.get("name", "—")[:20]  # truncate for button label
        kb.button(text=f"{flag} {name}", callback_data=f"{CB_COUNTRY_PICK}:{country_id}")

    # Pagination
    if total_pages > 1:
        row = []
        if page > 1:
            row.append(InlineKeyboardButton(
                text=BTN_BACK,
                callback_data=f"{CB_COUNTRY_PAGE}:{region}:{page - 1}"
            ))
        row.append(InlineKeyboardButton(
            text=f"{page}/{total_pages}",
            callback_data="noop"  # non-functional, just shows page
        ))
        if page < total_pages:
            row.append(InlineKeyboardButton(
                text=BTN_NEXT,
                callback_data=f"{CB_COUNTRY_PAGE}:{region}:{page + 1}"
            ))
        kb.row(*row)

    # Region selector (simplified - in future could be a dropdown)
    kb.button(text=BTN_TO_MENU, callback_data=CB_MENU)
    kb.adjust(1)  # countries in single column
    return kb.as_markup()


def news_kb(
    page: int,
    total_pages: int,
    items: list[dict],
) -> InlineKeyboardMarkup:
    """Keyboard for news list with pagination and detail buttons."""
    kb = InlineKeyboardBuilder()

    # Detail buttons for each news item (max 5 per page to keep callback data small)
    for i, item in enumerate(items):
        if i >= 5:
            break
        event_id = item.get("event_id", "")
        day = item.get("day", 0)
        kb.button(
            text=f"{BTN_DETAILS} #{day}",
            callback_data=f"{CB_NEWS_DETAILS}:{event_id}:{day}"
        )

    # Pagination
    if total_pages > 1:
        row = []
        if page > 1:
            row.append(InlineKeyboardButton(
                text=BTN_BACK,
                callback_data=f"{CB_NEWS_PAGE}:{page - 1}"
            ))
        row.append(InlineKeyboardButton(
            text=f"{page}/{total_pages}",
            callback_data="noop"
        ))
        if page < total_pages:
            row.append(InlineKeyboardButton(
                text=BTN_NEXT,
                callback_data=f"{CB_NEWS_PAGE}:{page + 1}"
            ))
        kb.row(*row)

    kb.button(text=BTN_REFRESH, callback_data=CB_NEWS)
    kb.button(text=BTN_TO_MENU, callback_data=CB_MENU)
    kb.adjust(1)
    return kb.as_markup()


def help_kb() -> InlineKeyboardMarkup:
    """Keyboard for help message."""
    kb = InlineKeyboardBuilder()
    kb.button(text=BTN_TO_MENU, callback_data=CB_MENU)
    return kb.as_markup()


def error_kb() -> InlineKeyboardMarkup:
    """Keyboard for error messages."""
    kb = InlineKeyboardBuilder()
    kb.button(text=BTN_TO_MENU, callback_data=CB_MENU)
    return kb.as_markup()


def success_kb() -> InlineKeyboardMarkup:
    """Keyboard for success messages (e.g., after country selection)."""
    kb = InlineKeyboardBuilder()
    kb.button(text=BTN_MY_COUNTRY, callback_data=CB_MY_COUNTRY)
    kb.button(text=BTN_TO_MENU, callback_data=CB_MENU)
    kb.adjust(1)
    return kb.as_markup()


# ──────────────────────────────────────────────────────────────────────
# Helpers
# ──────────────────────────────────────────────────────────────────────

def _flag(iso_a2: str) -> str:
    """Convert ISO 3166-1 alpha-2 to regional indicator emoji flag."""
    if not iso_a2 or len(iso_a2) != 2:
        return "🏳️"
    iso_a2 = iso_a2.upper()
    return "".join(chr(ord(c) + 127397) for c in iso_a2)


# ──────────────────────────────────────────────────────────────────────
# Callback data parsers
# ──────────────────────────────────────────────────────────────────────

def parse_country_pick(callback_data: str) -> Optional[str]:
    """Extract country_id from 'pick:<country_id>'."""
    if callback_data.startswith(f"{CB_COUNTRY_PICK}:"):
        return callback_data.split(":", 1)[1]
    return None


def parse_country_page(callback_data: str) -> Optional[tuple[str, int]]:
    """Extract (region, page) from 'cp:<region>:<page>'."""
    if callback_data.startswith(f"{CB_COUNTRY_PAGE}:"):
        parts = callback_data.split(":")
        if len(parts) == 3:
            return parts[1], int(parts[2])
    return None


def parse_news_page(callback_data: str) -> Optional[int]:
    """Extract page from 'np:<page>'."""
    if callback_data.startswith(f"{CB_NEWS_PAGE}:"):
        parts = callback_data.split(":")
        if len(parts) == 2:
            return int(parts[1])
    return None


def parse_news_details(callback_data: str) -> Optional[tuple[str, int]]:
    """Extract (event_id, day) from 'nd:<event_id>:<day>'."""
    if callback_data.startswith(f"{CB_NEWS_DETAILS}:"):
        parts = callback_data.split(":")
        if len(parts) == 3:
            return parts[1], int(parts[2])
    return None