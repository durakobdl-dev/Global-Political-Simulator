"""Pure command handlers for the Telegram bot.

Handlers take an update-ish object (user id + is_admin) and a sync
httpx.Client pointed at the FastAPI server, and return the text to
send. Keeping them pure makes the pin tests (plan phase 16) trivial —
no aiogram or live server needed.

    from app.bot.routers import handle_status, handle_pause, handle_resume
"""
from __future__ import annotations

import httpx

_API = ""  # base path; handlers build e.g. /api/sim
_START = "1991-01-01"


def handle_start(update, client_api: httpx.Client) -> str:
    """Register/acknowledge a new user."""
    return f"Hi, user {update.user}! Use /status to see the world."


def handle_status(update, client_api: httpx.Client) -> str:
    """World clock + player country snapshot, as text."""
    sim = client_api.get(_API + "/api/sim").json()
    world = client_api.get(_API + "/api/world").json()

    day = sim.get("day", 0)
    paused = sim.get("paused", False)
    lines = [
        f"Day {day} — {_calendar_label(day)} ({_START})",
        "Simulation " + ("paused" if paused else "running"),
    ]

    player = next((c for c in world if c.get("is_player")), None)
    if player:
        lines.append(
            f"Your country: {player.get('name', player.get('id', '?'))} "
            f"(GDP {player.get('gdp_usd', 0):,.0f} USD, "
            f"approval {player.get('approval', 0):.1f}%)"
        )
    return "\n".join(lines)


def handle_pause(update, client_api: httpx.Client,
                 admin_key: str = "change-me") -> str:
    if not getattr(update, "is_admin", False):
        return "Only an admin can pause the simulation."
    client_api.post(
        _API + "/api/admin/simulation/pause",
        headers={"X-Admin-Key": admin_key},
    )
    return "Paused."


def handle_resume(update, client_api: httpx.Client,
                 admin_key: str = "change-me") -> str:
    if not getattr(update, "is_admin", False):
        return "Only an admin can resume the simulation."
    client_api.post(
        _API + "/api/admin/simulation/resume",
        headers={"X-Admin-Key": admin_key},
    )
    return "Resumed."


def _calendar_label(day: int) -> str:
    from datetime import date, timedelta

    return (date(1991, 1, 1) + timedelta(days=day)).isoformat()
