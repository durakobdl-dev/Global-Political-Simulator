"""aiogram 3 bot: polling loop (separate process OR embedded in the web app).

Standalone (dev):
    TELEGRAM_BOT_TOKEN=... python -m app.bot

Embedded (prod, single process on Render): the web app starts polling in
its own event loop via :func:`start_bot` — a separate worker service
would idle-sleep on the free plan and stop receiving updates.

Commands: /start /status /pause /resume + an "Open game" inline button
deep-linking to the web Mini App (GPS_WEB_URL, default
http://localhost:5173).
"""
from __future__ import annotations

import asyncio
import logging
import os
import traceback
from types import SimpleNamespace
from typing import Any, Optional

import httpx
from aiogram import Bot, Dispatcher, F, Router
from aiogram.filters import CommandStart
from aiogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
)

from app.bot.middlewares import is_admin
from app.bot.routers import handle_pause, handle_resume, handle_start, handle_status
from app.core.config import settings
from app.database.db import SessionLocal

logger = logging.getLogger(__name__)

router = Router()

_ADMIN_KEY = os.environ.get("ADMIN_API_KEY", "change-me")
_API_BASE = settings.self_api_url
_WEB_URL = os.environ.get("GPS_WEB_URL", "http://localhost:5173")

_polling_task: Optional[asyncio.Task] = None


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


def _client() -> httpx.Client:
    return httpx.Client(base_url=_API_BASE, timeout=10.0)


@router.message(CommandStart())
async def start(message: Message, bot: Bot) -> None:
    with SessionLocal() as db:
        await message.answer(handle_start(_ns(message), db))


@router.message(F.text == "/status")
async def status(message: Message, bot: Bot) -> None:
    with SessionLocal() as db:
        text = handle_status(_ns(message), db)
    # Build inline keyboard only if GPS_WEB_URL is valid HTTPS
    _url = os.environ.get("GPS_WEB_URL", "http://localhost:5173")
    kb = None
    if _url.startswith("https://"):
        kb = InlineKeyboardMarkup(
            inline_keyboard=[
                [InlineKeyboardButton(text="Open game", url=_url)]
            ]
        )
    await message.answer(text, reply_markup=kb)


@router.message(F.text == "/pause")
async def pause(message: Message, bot: Bot) -> None:
    with SessionLocal() as db:
        await message.answer(handle_pause(_ns(message), db, _ADMIN_KEY))


@router.message(F.text == "/resume")
async def resume(message: Message, bot: Bot) -> None:
    with SessionLocal() as db:
        await message.answer(handle_resume(_ns(message), db, _ADMIN_KEY))


def _ns(message: Message) -> SimpleNamespace:
    user = message.from_user
    return SimpleNamespace(
        user=user.id if user else 0,
        is_admin=is_admin(message),
    )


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
    global _polling_task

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

    _polling_task = asyncio.create_task(_poll())

    def _log_death(t: asyncio.Task) -> None:
        if not t.cancelled() and t.exception() is not None:
            logger.error("[bot] polling task died: %s", t.exception())

    _polling_task.add_done_callback(_log_death)
    return _polling_task


async def stop_bot() -> None:
    """Cancel the polling task started by :func:`start_bot` (idempotent)."""
    global _polling_task

    task, _polling_task = _polling_task, None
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
