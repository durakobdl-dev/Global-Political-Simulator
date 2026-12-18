"""Telegram bot package (aiogram 3).

Public surface for the web app's single-process mode:
``start_bot`` / ``stop_bot`` — poll inside the app's event loop.
"""
from app.bot.main import start_bot, stop_bot

__all__ = ["start_bot", "stop_bot"]
