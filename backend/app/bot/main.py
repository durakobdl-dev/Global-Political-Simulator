"""aiogram 3 bot: polling loop (separate process OR embedded in the web app).

Standalone (dev):
    TELEGRAM_BOT_TOKEN=... python -m app.bot

Embedded (prod, single process on Render): the web app starts polling in
its own event loop via :func:`start_bot` — a separate worker service
would idle-sleep on the free plan and stop receiving updates.

Commands: /start /menu /status /pause /resume /help + inline callbacks.
All UI texts live in ``app.bot.texts``; keyboards in ``app.bot.keyboards``.
Handlers stay in this file so they can read live DB state and answer
callbacks by editing the current message (edit_text), not by spamming.
"""
from __future__ import annotations

import asyncio
import logging
import os
import traceback
from datetime import date, timedelta
from types import SimpleNamespace
from typing import Any, Optional

import httpx
from aiogram import Bot, Dispatcher, F, Router, types
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import Command, CommandStart
from aiogram.types import CallbackQuery, Message

from app.bot.keyboards import (
    CB_MENU,
    CB_MY_COUNTRY,
    CB_NEWS,
    CB_PLAY,
    CB_REFRESH,
    CB_NEW_GAME,
    CB_HELP,
    country_select_kb,
    help_kb,
    menu_kb,
    news_kb,
    parse_country_page,
    parse_country_pick,
    parse_news_details,
    parse_news_page,
    status_kb,
    success_kb,
)
from app.bot.routers import handle_pause, handle_resume, handle_start, handle_status
# Backward-compat alias: existing tests import `status` from app.bot.main
status = handle_status  # noqa: F811  # (update, session) -> str
from app.core.config import settings
from app.database.db import SessionLocal
from app.services.api import get_sim_status, get_world_snapshot
from app.services.news.service import NewsService
from app.bot.texts import (
    _fmt_int,
    format_country_select,
    format_error,
    format_help,
    format_menu,
    format_news,
    format_status,
    format_success,
    format_welcome,
)

logger = logging.getLogger(__name__)

router = Router()

_ADMIN_KEY = os.environ.get("ADMIN_API_KEY", "change-me")
_API_BASE = settings.self_api_url
_WEB_URL = os.environ.get("GPS_WEB_URL", "http://localhost:5173")

_POLLING_TASK: Optional[asyncio.Task] = None

# Countries are listed globally; region is just a grouping label for
# pagination. The real list comes from the DB (190 seeded countries).
_ALL_REGION = "Мир"


# ──────────────────────────────────────────────────────────────────────
# Task-death logging
# ──────────────────────────────────────────────────────────────────────

def _install_task_death_logging() -> None:
    """Log any background task death with the FULL traceback.

    The bot polling coroutine and anything scheduled inside it must
    never fail silently — standalone or embedded mode.
    """
    import asyncio as _aio

    orig_create_task = _aio.create_task

    def _logged_create_task(coro, **kwargs: Any) -> _aio.Task:
        task = orig_create_task(coro, **kwargs)

        def _done(t: _aio.Task) -> None:
            if t.cancelled():
                return
            exc = t.exception()
            if exc is None:
                return
            logger.error(
                "[bot:bg] background task died:\n%s",
                "".join(traceback.format_exception(type(exc), exc, exc.__traceback__)),
            )

        task.add_done_callback(_done)
        return task

    _aio.create_task = _logged_create_task
    logger.debug("[bot] installed asyncio task-death logging")


# ──────────────────────────────────────────────────────────────────────
# Helpers
# ──────────────────────────────────────────────────────────────────────

def _ns(message: Message) -> SimpleNamespace:
    user = message.from_user
    return SimpleNamespace(
        user=user.id if user else 0,
        is_admin=False,
    )


async def _safe_edit(
    message: Message,
    text: str,
    reply_markup=None,
) -> None:
    """Edit a message text, silently ignoring "message is not modified"."""
    try:
        await message.edit_text(text, reply_markup=reply_markup, parse_mode="HTML")
    except TelegramBadRequest as exc:
        if "message is not modified" in str(exc):
            return
        logger.warning("edit_text failed: %s", exc)
    except Exception:
        logger.exception("edit_text failed unexpectedly")


async def _safe_answer(message: Message, text: str, reply_markup=None) -> None:
    """Answer a message (fallback when edit isn't possible)."""
    await message.answer(text, reply_markup=reply_markup, parse_mode="HTML")


def _date_str(day: int) -> str:
    return (date(1991, 1, 1) + timedelta(days=day)).isoformat()


async def _has_player(db) -> bool:
    """True if any country in the world is flagged as player."""
    try:
        world = get_world_snapshot(db)
        return any(c.get("is_player") for c in world)
    except Exception:
        return False


async def _load_world(db) -> list[dict]:
    return get_world_snapshot(db)


async def _render_status(message: Message, db) -> None:
    """Render the country dashboard into ``message`` (edit if possible)."""
    sim = get_sim_status(db)
    day = sim.get("day", 0)
    world = await _load_world(db)
    player = next((c for c in world if c.get("is_player")), None)

    if player is None:
        await _safe_edit(
            message,
            format_error("no_player_country"),
            reply_markup=menu_kb(has_country=False),
        )
        return

    text = format_status(country=player, day=day, date_str=_date_str(day))
    await _safe_edit(message, text, reply_markup=status_kb(web_url=_WEB_URL))


async def _render_news_page(message: Message, db, page: int) -> None:
    """Render news page N into ``message`` (edit if possible)."""
    service = NewsService(db, None)  # bus unused for read-only queries
    items = service.latest(limit=100)

    per_page = 5
    total_pages = max(1, (len(items) + per_page - 1) // per_page)
    page = max(1, min(page, total_pages))
    start = (page - 1) * per_page
    page_items = items[start : start + per_page]

    news_data = [
        {
            "category": it.category,
            "title": it.title,
            "body": it.body,
            "day": it.day,
            "event_id": it.event_id or "",
        }
        for it in page_items
    ]

    text = format_news(news_data, day=0, page=page, total_pages=total_pages)
    kb = news_kb(page=page, total_pages=total_pages, items=news_data)
    await _safe_edit(message, text, reply_markup=kb)


async def _render_country_select(message: Message, db, page: int = 1) -> None:
    """Render country selection page N into ``message`` (edit if possible)."""
    world = await _load_world(db)
    # Limit to first N countries for page 1, but keep pagination simple:
    # the world has 190 countries, 10 per page.
    per_page = 10
    total_pages = max(1, (len(world) + per_page - 1) // per_page)
    page = max(1, min(page, total_pages))
    start = (page - 1) * per_page
    page_items = world[start : start + per_page]

    text = format_country_select(
        page_items,
        region_name=_ALL_REGION,
        page=page,
        total_pages=total_pages,
    )
    kb = country_select_kb(
        region=_ALL_REGION,
        page=page,
        total_pages=total_pages,
        countries=page_items,
    )
    await _safe_edit(message, text, reply_markup=kb)


# ──────────────────────────────────────────────────────────────────────
# Commands
# ──────────────────────────────────────────────────────────────────────

@router.message(CommandStart())
async def start(message: Message, bot: Bot) -> None:
    """Title screen with main menu keyboard."""
    with SessionLocal() as db:
        has_player = await _has_player(db)
    # Personalized welcome for returning players.
    if has_player:
        with SessionLocal() as db:
            sim = get_sim_status(db)
            day = sim.get("day", 0)
        text = format_welcome(is_returning=True, day=day)
    else:
        text = format_welcome(is_returning=False)
    await message.answer(
        text,
        reply_markup=menu_kb(has_country=has_player),
        parse_mode="HTML",
    )


@router.message(Command("menu"))
async def menu_cmd(message: Message, bot: Bot) -> None:
    """Return to the main menu from any state."""
    with SessionLocal() as db:
        has_player = await _has_player(db)
    await _safe_edit(
        message,
        format_menu(),
        reply_markup=menu_kb(has_country=has_player),
    )


@router.message(Command("help"))
async def help_cmd(message: Message, bot: Bot) -> None:
    """Help message."""
    await _safe_answer(
        message,
        format_help(settings.SECONDS_PER_GAME_DAY),
        reply_markup=help_kb(),
    )


@router.message(Command("status"))
async def status_cmd(message: Message, bot: Bot) -> None:
    """Country dashboard — formatted with blocks and dynamics."""
    with SessionLocal() as db:
        await _render_status(message, db)


@router.message(Command("pause"))
async def pause_cmd(message: Message, bot: Bot) -> None:
    with SessionLocal() as db:
        out = handle_pause(_ns(message), db, _ADMIN_KEY)
    await _safe_answer(message, out, reply_markup=menu_kb())


@router.message(Command("resume"))
async def resume_cmd(message: Message, bot: Bot) -> None:
    with SessionLocal() as db:
        out = handle_resume(_ns(message), db, _ADMIN_KEY)
    await _safe_answer(message, out, reply_markup=menu_kb())


# ──────────────────────────────────────────────────────────────────────
# Callback handlers
# ──────────────────────────────────────────────────────────────────────

@router.callback_query(F.data == CB_MENU)
async def cb_menu(call: CallbackQuery, bot: Bot) -> None:
    await call.answer("Готово")
    with SessionLocal() as db:
        has_player = await _has_player(db)
    await _safe_edit(
        call.message,
        format_menu(),
        reply_markup=menu_kb(has_country=has_player),
    )


@router.callback_query(F.data == CB_PLAY)
async def cb_play(call: CallbackQuery, bot: Bot) -> None:
    await call.answer("Загружаю…")
    with SessionLocal() as db:
        await _render_country_select(call.message, db, page=1)


@router.callback_query(F.data == CB_NEW_GAME)
async def cb_new_game(call: CallbackQuery, bot: Bot) -> None:
    await call.answer("Загружаю…")
    with SessionLocal() as db:
        await _render_country_select(call.message, db, page=1)


@router.callback_query(F.data == CB_MY_COUNTRY)
async def cb_my_country(call: CallbackQuery, bot: Bot) -> None:
    await call.answer("Загружаю…")
    with SessionLocal() as db:
        await _render_status(call.message, db)


@router.callback_query(F.data == CB_NEWS)
async def cb_news(call: CallbackQuery, bot: Bot) -> None:
    await call.answer("Загружаю…")
    with SessionLocal() as db:
        await _render_news_page(call.message, db, page=1)


@router.callback_query(F.data == CB_HELP)
async def cb_help(call: CallbackQuery, bot: Bot) -> None:
    await call.answer("Готово")
    await _safe_edit(
        call.message,
        format_help(settings.SECONDS_PER_GAME_DAY),
        reply_markup=help_kb(),
    )


@router.callback_query(F.data == CB_REFRESH)
async def cb_refresh(call: CallbackQuery, bot: Bot) -> None:
    """Refresh the current message — re-render whatever screen it shows."""
    await call.answer("Обновляю…")
    with SessionLocal() as db:
        # Fallback: re-render the country dashboard if available.
        try:
            await _render_status(call.message, db)
        except Exception:
            await _safe_edit(
                call.message,
                format_menu(),
                reply_markup=menu_kb(),
            )


# ---- pagination / detail callbacks ----

@router.callback_query(F.data.startswith("cp:"))
async def cb_country_page(call: CallbackQuery, bot: Bot) -> None:
    parsed = parse_country_page(call.data)
    if parsed is None:
        await _expired(call)
        return
    region, page = parsed
    await call.answer("Загружаю…")
    with SessionLocal() as db:
        await _render_country_select(call.message, db, page=page)


@router.callback_query(F.data.startswith("np:"))
async def cb_news_page(call: CallbackQuery, bot: Bot) -> None:
    parsed = parse_news_page(call.data)
    if parsed is None:
        await _expired(call)
        return
    page = parsed
    await call.answer("Загружаю…")
    with SessionLocal() as db:
        await _render_news_page(call.message, db, page=page)


@router.callback_query(F.data.startswith("nd:"))
async def cb_news_details(call: CallbackQuery, bot: Bot) -> None:
    parsed = parse_news_details(call.data)
    if parsed is None:
        await _expired(call)
        return
    event_id, day = parsed
    await call.answer("Открываю…")
    url = f"{_WEB_URL}/news/{event_id}" if _WEB_URL else ""
    text = (
        "📰 <b>Новость</b>\n\n"
        f"<i>Событие от дня {day}</i>\n\n"
        "Открыть подробности в веб-версии:"
    )
    kb = types.InlineKeyboardMarkup(
        inline_keyboard=[
            [types.InlineKeyboardButton(text="Открыть в игре", url=url)],
            [types.InlineKeyboardButton(
                text="◀️ Назад к новостям", callback_data=CB_NEWS)],
        ]
    )
    await _safe_edit(call.message, text, reply_markup=kb)


@router.callback_query(F.data.startswith("pick:"))
async def cb_country_pick(call: CallbackQuery, bot: Bot) -> None:
    country_id = parse_country_pick(call.data)
    if country_id is None:
        await _expired(call)
        return
    await call.answer("Загружаю…")

    with SessionLocal() as db:
        world = await _load_world(db)
        country = next((c for c in world if c["id"] == country_id), None)

    if country is None:
        await _safe_edit(
            call.message,
            format_error("country_not_found"),
            reply_markup=menu_kb(),
        )
        return

    text = format_success(
        "country_selected",
        id=country.get("id", ""),
        name=country.get("name", ""),
    )
    await _safe_edit(call.message, text, reply_markup=success_kb())


# ──────────────────────────────────────────────────────────────────────
# Unknown callback handler
# ──────────────────────────────────────────────────────────────────────

@router.callback_query()
async def cb_unknown(call: CallbackQuery, bot: Bot) -> None:
    await call.answer("Кнопка устарела")
    await _safe_edit(
        call.message,
        format_error("callback_expired"),
        reply_markup=menu_kb(),
    )


# ──────────────────────────────────────────────────────────────────────
# Internal helpers for UI screens
# ──────────────────────────────────────────────────────────────────────

async def _expired(call: CallbackQuery) -> None:
    await _safe_edit(
        call.message,
        format_error("callback_expired"),
        reply_markup=menu_kb(),
    )


# ──────────────────────────────────────────────────────────────────────
# Bot build / lifecycle
# ──────────────────────────────────────────────────────────────────────

def _build(token: str):
    """Dispatcher + Bot pair (pure — no asyncio, no env reads)."""
    dp = Dispatcher()
    dp.include_router(router)
    bot = Bot(token=token)
    return dp, bot


def start_bot(app=None) -> Optional[asyncio.Task]:
    """Start bot polling inside the running event loop (prod single
    process). Returns the polling task, or None when no token is
    configured (dev web-only mode: the bot stays off). Must be called
    from within an async context (lifespan) — or with a loop running."""
    global _POLLING_TASK

    from app.core.config import settings

    token = settings.bot_token
    if not token:
        logger.info("[bot] BOT_TOKEN/TELEGRAM_BOT_TOKEN not set — bot polling disabled")
        return None

    async def _poll() -> None:
        dp, bot = _build(token)
        logger.info("[bot] polling (web app: %s, api: %s)", _WEB_URL, _API_BASE)
        try:
            await dp.start_polling(bot)
        finally:
            await bot.session.close()

    _POLLING_TASK = asyncio.create_task(_poll())

    def _log_death(t: asyncio.Task) -> None:
        if not t.cancelled() and t.exception() is not None:
            logger.error("[bot] polling task died: %s", t.exception())

    _POLLING_TASK.add_done_callback(_log_death)
    return _POLLING_TASK


async def stop_bot() -> None:
    """Cancel the polling task started by :func:`start_bot` (idempotent)."""
    global _POLLING_TASK

    task, _POLLING_TASK = _POLLING_TASK, None
    if task is not None:
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass


async def main() -> None:
    from app.core.config import settings

    token = settings.TELEGRAM_BOT_TOKEN
    if not token:
        raise SystemExit(
            "TELEGRAM_BOT_TOKEN is not set — get a token from @BotFather "
            "and export it before running the bot."
        )
    _install_task_death_logging()
    dp, bot = _build(token)
    logger.info("[bot] polling (web app: %s, api: %s) — Ctrl+C to stop", _WEB_URL, _API_BASE)
    try:
        await dp.start_polling(bot)
    finally:
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
