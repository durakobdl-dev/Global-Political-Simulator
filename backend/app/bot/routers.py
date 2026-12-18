"""Pure command handlers for the Telegram bot.

Handlers take an update-ish object (user id + is_admin) and a sync
SQLAlchemy session, and return the text to send. They call the shared
service layer directly (no HTTP self-calls) — avoids deadlock where an
async aiogram handler would block the event loop waiting on its own
FastAPI endpoint.

    from app.bot.routers import handle_status, handle_pause, handle_resume
    from app.database.db import SessionLocal

    with SessionLocal() as db:
        text = handle_status(..., db)
"""
from __future__ import annotations

from app.core.config import settings
from app.services.api import get_sim_status, get_world_snapshot
from sqlalchemy.orm import Session

_START = "1991-01-01"


def handle_start(update, session: Session) -> str:
    """Register/acknowledge a new user."""
    return f"Hi, user {update.user}! Use /status to see the world."


def handle_status(update, session: Session) -> str:
    """World clock + player country snapshot, as text.

    Calls the shared service layer directly (no HTTP).
    """
    sim = get_sim_status(session)
    world = get_world_snapshot(session)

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


def handle_pause(update, session: Session, admin_key: str = "change-me") -> str:
    if not getattr(update, "is_admin", False):
        return "Only an admin can pause the simulation."
    from app.models.admin import get_sim_state
    state = get_sim_state(session)
    state.paused = True
    session.commit()
    return "Paused."


def handle_resume(update, session: Session, admin_key: str = "change-me") -> str:
    if not getattr(update, "is_admin", False):
        return "Only an admin can resume the simulation."
    from app.models.admin import get_sim_state
    state = get_sim_state(session)
    state.paused = False
    session.commit()
    return "Resumed."


def _calendar_label(day: int) -> str:
    from datetime import date, timedelta

    return (date(1991, 1, 1) + timedelta(days=day)).isoformat()
