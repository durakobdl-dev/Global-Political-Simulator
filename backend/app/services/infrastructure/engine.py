"""Infrastructure engine.

Investment has logarithmic diminishing returns toward the 0..100 cap:
``index += gain * (1 - index / 100)`` so repeated spending asymptotically
approaches 100 and can never exceed it. Logistics feeds a trade multiplier
(Phase 11 tariffs multiply on top); hospitals/schools feed the country's
health/education indices once per game-year via ``yearly_infra_tick``.
All deterministic — no randomness anywhere in this module.
"""
from __future__ import annotations

from sqlalchemy.orm import Session

from app.models.country import Country
from app.models.infrastructure import Infrastructure

TARGETS = ("logistics", "hospitals", "schools", "grid")


def _ensure_profile(country_id: str, session: Session) -> Infrastructure:
    profile = session.get(Infrastructure, country_id)
    if profile is None:
        profile = Infrastructure(country_id=country_id)
        session.add(profile)
        session.flush()
    return profile


def invest_infra(session: Session, country_id: str, target: str, cost: float) -> float:
    """Invest ``cost`` USD into one infrastructure index.

    Returns the new index value (0..100). Raises ValueError for an unknown
    target. Deducts the cost from the country budget when one exists
    (clamped at 0 so budgets never go negative here).
    """
    if target not in TARGETS:
        raise ValueError(f"unknown infrastructure target: {target}")
    profile = _ensure_profile(country_id, session)
    current = getattr(profile, target) or 0.0
    gain = min(5.0, max(0.0, cost) / 1e9)
    new_value = min(100.0, current + gain * (1.0 - current / 100.0))
    setattr(profile, target, new_value)

    country = session.get(Country, country_id)
    if country is not None and cost > 0:
        country.gov_budget_usd = max(0.0, (country.gov_budget_usd or 0.0) - cost)
    session.flush()
    return new_value


def trade_multiplier(session: Session, country_id: str) -> float:
    """Trade volume multiplier from logistics: 1.0 + logistics/200 (cap 1.5)."""
    profile = session.get(Infrastructure, country_id)
    if profile is None:
        return 1.0
    return min(1.5, 1.0 + (profile.logistics or 0.0) / 200.0)


def yearly_infra_tick(session: Session, country) -> None:
    """Feed hospitals/schools into health/education indices (once per year)."""
    profile = session.get(Infrastructure, country.id)
    if profile is None:
        return
    health_delta = min(2.0, (profile.hospitals or 0.0) * 0.05)
    education_delta = min(2.0, (profile.schools or 0.0) * 0.05)
    country.health_index = min(100.0, max(0.0, (country.health_index or 0.0) + health_delta))
    country.education_index = min(100.0, max(0.0, (country.education_index or 0.0) + education_delta))
    session.flush()
