"""Admin panel API — every endpoint requires the ``X-Admin-Key`` header.

Per ТЗ section 23: access is checked on the server side and every
admin action is written to the audit journal (``EventLog``, category
``"admin"``).
"""
from __future__ import annotations

import json
from datetime import date
from typing import Optional
from uuid import uuid4

from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.config import settings
from app.database.db import get_db
from app.models.admin import get_sim_state
from app.models.country import Country
from app.models.event import EventLog
from app.simulation.events.event import GameEvent
from app.simulation.events.event_bus import EventBus
from app.services.news.service import NewsService

router = APIRouter(prefix="/api/admin", tags=["admin"])

_START = date(1991, 1, 1)

# Bounded, explicit allow-list of Country columns admin may edit.
EDITABLE_COUNTRY_FIELDS = {
    "name", "iso_a3", "population", "gdp_usd", "gdp_per_capita_usd",
    "gov_budget_usd", "public_debt_usd", "inflation_pct", "unemployment_pct",
    "political_system", "currency_code", "capital", "approval", "tax_rate_pct",
    "rd_share",
}


def _require_admin_key(
    x_admin_key: Optional[str] = Header(default=None, alias="X-Admin-Key"),
) -> None:
    # alias="X-Admin-Key": FastAPI otherwise maps param names to hyphens.
    if x_admin_key != settings.ADMIN_API_KEY:
        raise HTTPException(status_code=403, detail="Invalid or missing admin key")


def _current_day(db: Session) -> int:
    """Day index of the admin-set calendar date (0 when never set)."""
    cal = get_sim_state(db).calendar_date
    return max(0, (cal - _START).days) if cal is not None else 0


def _audit(db: Session, action: str, detail: dict, country_id: Optional[str] = None) -> None:
    """Append an admin action to the audit journal."""
    log = EventLog(
        id=str(uuid4()),
        day=_current_day(db),
        category="admin",
        title=f"admin: {action}",
        country_id=country_id,
        payload=detail,
    )
    db.add(log)
    db.commit()


class TimeSet(BaseModel):
    date: str  # ISO format; validated manually so bad input yields 400


class TriggerEventBody(BaseModel):
    category: str
    payload: dict = {}
    country_id: Optional[str] = None


def _publish_news(db: Session, event: GameEvent) -> None:
    """Deliver the event to the news pipeline (dedupe is DB-backed, so a
    throwaway bus per call is safe and leaves no handlers behind)."""
    bus = EventBus()
    NewsService(db, bus)
    bus.publish(event)


@router.post("/time/set")
def set_time(body: TimeSet, db: Session = Depends(get_db),
             _key: None = Depends(_require_admin_key)):
    try:
        new_date = date.fromisoformat(body.date)
    except ValueError:
        raise HTTPException(status_code=400, detail="date must be ISO format (YYYY-MM-DD)")
    state = get_sim_state(db)
    state.calendar_date = new_date
    _audit(db, f"set_time {new_date.isoformat()}", {"date": new_date.isoformat()})
    return {"date": new_date.isoformat()}


@router.post("/simulation/pause")
def pause(db: Session = Depends(get_db), _key: None = Depends(_require_admin_key)):
    state = get_sim_state(db)
    state.paused = True
    _audit(db, "pause simulation", {})
    db.commit()
    return {"paused": True}


@router.post("/simulation/resume")
def resume(db: Session = Depends(get_db), _key: None = Depends(_require_admin_key)):
    state = get_sim_state(db)
    state.paused = False
    _audit(db, "resume simulation", {})
    db.commit()
    return {"paused": False}


@router.post("/countries/{country_id}/edit")
def edit_country(country_id: str, fields: dict,
                 db: Session = Depends(get_db),
                 _key: None = Depends(_require_admin_key)):
    country = db.get(Country, country_id)
    if country is None:
        raise HTTPException(status_code=404, detail="Country not found")
    applied = []
    for name, value in fields.items():
        if name not in EDITABLE_COUNTRY_FIELDS:
            continue
        setattr(country, name, value)
        applied.append(name)
    _audit(db, f"edit country {country_id}", {"fields": {k: fields[k] for k in applied}},
           country_id=country_id)
    db.commit()
    return {"applied": applied}


@router.post("/trigger-event")
def trigger_event(body: TriggerEventBody,
                  db: Session = Depends(get_db),
                  _key: None = Depends(_require_admin_key)):
    day = _current_day(db)
    event = GameEvent(category=body.category, title=body.category,
                      day=day, country_id=body.country_id,
                      payload=body.payload or {})
    _publish_news(db, event)
    _audit(db, f"trigger event {body.category}",
           {"category": body.category, "payload": body.payload,
            "country_id": body.country_id, "event_id": event.id},
           country_id=body.country_id)
    db.commit()
    return {"event_id": event.id, "day": day}


@router.get("/export")
def export(db: Session = Depends(get_db), _key: None = Depends(_require_admin_key)):
    state = get_sim_state(db)
    countries = []
    for c in db.query(Country).order_by(Country.id).all():
        countries.append({
            "id": c.id, "name": c.name, "population": c.population,
            "gdp_usd": c.gdp_usd, "gdp_per_capita_usd": c.gdp_per_capita_usd,
            "inflation_pct": c.inflation_pct, "unemployment_pct": c.unemployment_pct,
            "tax_rate_pct": c.tax_rate_pct, "approval": c.approval,
            "is_player": c.is_player,
        })
    from app.models.news import NewsItem
    return {
        "sim": {"paused": bool(state.paused),
                "calendar_date": state.calendar_date.isoformat()
                if state.calendar_date else None},
        "countries": countries,
        "news_count": db.query(NewsItem).count(),
    }
