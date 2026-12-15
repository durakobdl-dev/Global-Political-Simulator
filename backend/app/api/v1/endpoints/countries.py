"""Read + policy-action endpoints for countries (frontend Dashboard).

Every button on the frontend maps to a real action here — no stubs.
"""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.database.db import get_db
from app.models.admin import get_sim_state
from app.models.country import Country

router = APIRouter(prefix="/api", tags=["countries"])

_START_INDEX = 0  # SimState.calendar_date drives the day when set


def _day(db: Session) -> int:
    cal = get_sim_state(db).calendar_date
    if cal is None:
        return _START_INDEX
    from datetime import date
    return max(0, (cal - date(1991, 1, 1)).days)


def _card(c: Country) -> dict:
    return {
        "id": c.id, "name": c.name, "population": c.population,
        "gdp_usd": c.gdp_usd, "gdp_per_capita_usd": c.gdp_per_capita_usd,
        "inflation_pct": c.inflation_pct, "unemployment_pct": c.unemployment_pct,
        "tax_rate_pct": c.tax_rate_pct, "approval": c.approval,
        "public_debt_usd": c.public_debt_usd, "rd_share": c.rd_share,
        "political_system": c.political_system, "is_player": c.is_player,
    }


@router.get("/sim")
def sim(db: Session = Depends(get_db)):
    """Public world-clock status for the Dashboard header."""
    state = get_sim_state(db)
    from app.models.snapshot import WorldSnapshot
    last = (db.query(WorldSnapshot.day)
            .order_by(WorldSnapshot.day.desc()).first())
    day = max(_day(db), last[0] if last is not None else 0)
    return {"day": day, "paused": bool(state.paused)}


@router.get("/world")
def world(db: Session = Depends(get_db)):
    rows = db.query(Country).order_by(Country.id).all()
    return [_card(c) for c in rows]


@router.get("/countries/{country_id}")
def get_country(country_id: str, db: Session = Depends(get_db)):
    c = db.get(Country, country_id)
    if c is None:
        raise HTTPException(status_code=404, detail="Country not found")
    return _card(c)


@router.get("/countries/{country_id}/regions")
def get_regions(country_id: str, db: Session = Depends(get_db)):
    """Statistical regions of a country (map overlay data)."""
    if db.get(Country, country_id) is None:
        raise HTTPException(status_code=404, detail="Country not found")
    from app.models.region import Region
    rows = (db.query(Region)
            .filter_by(country_id=country_id)
            .order_by(Region.id).all())
    return [
        {"id": r.id, "name": r.name, "weight": r.weight,
         "population": r.population, "gdp_usd": r.gdp_usd,
         "development_index": r.development_index, "unrest": r.unrest}
        for r in rows
    ]


class PolicyBody(BaseModel):
    action: str
    value: Optional[float] = None
    target: Optional[str] = None
    kind: Optional[str] = None


@router.post("/countries/{country_id}/policy")
def post_policy(country_id: str, body: PolicyBody,
                db: Session = Depends(get_db)):
    c = db.get(Country, country_id)
    if c is None:
        raise HTTPException(status_code=404, detail="Country not found")

    from app.services.diplomacy import relations as diplo
    from app.services.infrastructure.engine import invest_infra

    action = body.action
    day = _day(db)

    if action == "set_tax_rate":
        # No value = "raise tax" (button action): +5 points, clamped at 100.
        if body.value is None:
            c.tax_rate_pct = min(100.0, (c.tax_rate_pct or 0.0) + 5.0)
        elif not 0 <= body.value <= 100:
            raise HTTPException(status_code=400, detail="value must be 0..100")
        else:
            c.tax_rate_pct = float(body.value)
    elif action == "invest":
        if body.value is None or body.value < 0:
            raise HTTPException(status_code=400, detail="value (USD) required")
        c.gov_budget_usd = (c.gov_budget_usd or 0.0) + body.value
    elif action == "rd":
        if body.value is None or not 0 <= body.value <= 0.2:
            raise HTTPException(status_code=400,
                               detail="value: R&D share of budget, 0..0.2")
        c.rd_share = float(body.value)
    elif action == "infrastructure":
        if body.target not in ("logistics", "hospitals", "schools", "grid"):
            raise HTTPException(status_code=400,
                                detail="target must be logistics|hospitals|schools|grid")
        result = invest_infra(db, country_id, body.target, body.value or 0.0)
        db.commit()
        return {"action": action, "result": result, "target": body.target}
    elif action in ("declare_war", "make_peace", "treaty"):
        if body.target is None:
            raise HTTPException(status_code=400, detail="target country required")
        other = db.get(Country, body.target)
        if other is None:
            raise HTTPException(status_code=404, detail="target country not found")
        if body.target == country_id:
            raise HTTPException(status_code=400, detail="cannot act on self")
        rel = diplo.get_relation(db, country_id, body.target)
        if action == "declare_war":
            diplo.declare_war(db, country_id, body.target, day=day)
        elif action == "make_peace":
            rel.at_war = False
            rel.score = min(100.0, rel.score + 20.0)
        else:  # treaty
            diplo.sign_treaty(db, country_id, body.target,
                              kind=body.kind or "treaty", day=day)
        db.commit()
        return {"action": action, "target": body.target,
                "score": rel.score, "at_war": rel.at_war,
                "trade_agreement": rel.trade_agreement}

    else:
        raise HTTPException(status_code=400, detail=f"unknown action: {action}")

    db.commit()
    return {"action": action, "result": _card(c)}
