"""Service layer for API endpoints — shared by FastAPI routes and bot handlers.

This eliminates HTTP self-calls from the bot (which caused deadlock:
async aiogram handler → sync httpx → same event loop → ReadTimeout).

Usage (FastAPI):
    from app.services.api import get_sim_status, get_world_snapshot
    @router.get("/sim")
    def sim(db: Session = Depends(get_db)):
        return get_sim_status(db)

Usage (bot handler):
    from app.services.api import get_sim_status, get_world_snapshot
    def handle_status(update, session):
        sim = get_sim_status(session)
        world = get_world_snapshot(session)
        ...
"""
from __future__ import annotations

from sqlalchemy.orm import Session

from app.models.admin import get_sim_state
from app.models.country import Country
from app.models.snapshot import WorldSnapshot


def get_sim_status(db: Session) -> dict:
    """Return the current simulation status (day + paused).

    Shared by FastAPI /api/sim and bot /status handler.
    """
    state = get_sim_state(db)
    last = db.query(WorldSnapshot.day).order_by(WorldSnapshot.day.desc()).first()
    day = max(_day_index(db), last[0] if last is not None else 0)
    return {"day": day, "paused": bool(state.paused)}


def get_world_snapshot(db: Session) -> list[dict]:
    """Return the current world snapshot (all countries as dicts).

    Shared by FastAPI /api/world and bot /status handler.
    """
    rows = db.query(Country).order_by(Country.id).all()
    return [_card(c) for c in rows]


def _day_index(db: Session) -> int:
    cal = get_sim_state(db).calendar_date
    if cal is None:
        return 0
    from datetime import date
    return max(0, (cal - date(1991, 1, 1)).days)


def _card(c: Country) -> dict:
    return {
        "id": c.id,
        "name": c.name,
        "population": c.population,
        "gdp_usd": c.gdp_usd,
        "gdp_per_capita_usd": c.gdp_per_capita_usd,
        "inflation_pct": c.inflation_pct,
        "unemployment_pct": c.unemployment_pct,
        "tax_rate_pct": c.tax_rate_pct,
        "approval": c.approval,
        "public_debt_usd": c.public_debt_usd,
        "rd_share": c.rd_share,
        "political_system": c.political_system,
        "is_player": c.is_player,
    }
