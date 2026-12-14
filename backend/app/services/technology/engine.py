"""Technology engine — R&D investment drives per-country tech levels.

Each country has a set of named research domains (Technology rows). Investing
R&D budget converts into research points; crossing a deterministic threshold
advances the domain's level. Tech multiplier = 1 + 0.02 * sum(levels), capped
at 1.5, and feeds compute_gdp each tick.
"""
from __future__ import annotations

import math
from sqlalchemy.orm import Session

from app.models.technology import Technology


# Research point threshold to reach level L from L-1 (deterministic curve).
def _threshold(level: int) -> float:
    # level 1 needs 1e9, grows ~1.5x each level (deterministic).
    return 1e9 * (1.5 ** max(0, level))


def _ensure_domains(country_id: str, session: Session) -> list[Technology]:
    domains = session.query(Technology).filter_by(country_id=country_id).all()
    if not domains:
        # seed a small set of baseline domains so R&D always has somewhere to go
        for name in ("industry", "services", "agriculture", "energy"):
            session.add(Technology(country_id=country_id, name=name, level=0, research_points=0.0))
        session.flush()
        domains = session.query(Technology).filter_by(country_id=country_id).all()
    return domains


def invest_rd(country, rd_share: float = 0.0, session: Session = None) -> float:
    """Invest a fraction of the country's budget into R&D.

    Returns total research points added this call. Side effect: advances
    domain levels when research_points crosses thresholds.
    """
    if session is None:
        # allow callers that pass session via country._session? fall back to None
        session = getattr(country, "_session", None)
    if session is None:
        return 0.0
    gdp = country.gdp_usd or 0.0
    budget = country.gov_budget_usd or (0.2 * gdp)
    rd_budget = budget * rd_share
    efficiency = 1.0  # baseline; level-based efficiency could extend here
    points = rd_budget * efficiency
    domains = _ensure_domains(country.id, session)
    # distribute points across domains deterministically (round-robin by level)
    if domains:
        per = points / len(domains)
        for d in domains:
            d.research_points = (d.research_points or 0.0) + per
            # advance levels while threshold crossed
            while d.research_points >= _threshold(d.level + 1):
                d.research_points -= _threshold(d.level + 1)
                d.level += 1
    session.flush()
    return points


def tech_multiplier(session: Session, country_id: str) -> float:
    domains = session.query(Technology).filter_by(country_id=country_id).all()
    total_level = sum(d.level or 0 for d in domains)
    mult = 1.0 + 0.02 * total_level
    return min(mult, 1.5)


def advance_level(domain: Technology) -> None:
    domain.level = (domain.level or 0) + 1
