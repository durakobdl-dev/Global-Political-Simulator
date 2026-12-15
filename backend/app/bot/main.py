"""aiogram 3 bot entry point (separate process — NOT mounted in FastAPI).

Run:
    TELEGRAM_BOT_TOKEN=... python -m app.bot

Commands: /start /status /pause /resume + an "Open game" inline button
deep-linking to the web Mini App (GPS_WEB_URL, default
http://localhost:5173).
"""
from __future__ import annotations

import os

import httpx
from aiogram import Bot, F, Router
from aiogram.filters import CommandStart
from aiogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
)

from app.bot.middlewares import is_admin
from app.bot.routers import handle_pause, handle_resume, handle_start, handle_status

router = Router()

_ADMIN_KEY = os.environ.get("ADMIN_API_KEY", "change-me")
_API_BASE = os.environ.get("GPS_API_BASE", "http://localhost:8000")
_WEB_URL = os.environ.get("GPS_WEB_URL", "http://localhost:5173")


def _client() -> httpx.Client:
    return httpx.Client(base_url=_API_BASE, timeout=10.0)


@router.message(CommandStart())
async def start(message: Message, bot: Bot) -> None:
    await message.answer(handle_start(_ns(message), _client()))


@router.message(F.text == "/status")
async def status(message: Message, bot: Bot) -> None:
    text = handle_status(_ns(message), _client())
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="Open game", url=_WEB_URL)]
        ]
    )
    await message.answer(text, reply_markup=kb)


@router.message(F.text == "/pause")
async def pause(message: Message, bot: Bot) -> None:
    await message.answer(handle_pause(_ns(message), _client(), _ADMIN_KEY))


@router.message(F.text == "/resume")
async def resume(message: Message, bot: Bot) -> None:
    await message.answer(handle_resume(_ns(message), _client(), _ADMIN_KEY))


def _ns(message: Message):
    from types import SimpleNamespace

    return SimpleNamespace(
        user=message.from_user.id if message.from_user else 0,
        is_admin=is_admin(message.from_user.id) if message.from_user else False,
    )


async def main() -> None:
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "")
    if not token:
        raise SystemExit(
            "TELEGRAM_BOT_TOKEN is not set — get a token from @BotFather "
            "and export it before running the bot."
        )
    from aiogram import Dispatcher

    dp = Dispatcher()
    dp.include_router(router)
    bot = Bot(token=token)
    print(f"[bot] polling (web app: {_WEB_URL}, api: {_API_BASE}) — Ctrl+C to stop")
    try:
        await dp.start_polling(bot)
    finally:
        await bot.session.close()


if __name__ == "__main__":
    import asyncio

    asyncio.run(main())
