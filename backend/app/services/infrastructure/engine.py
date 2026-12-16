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


def trade_multiplier(country_id: str, infrastructure_map: dict = None) -> float:
    """Trade volume multiplier from logistics: 1.0 + logistics/200 (cap 1.5).

    Uses in-memory infrastructure_map dict instead of session.query.
    If no map is provided, falls back to 1.0."""
    if infrastructure_map is not None and country_id in infrastructure_map:
        profile = infrastructure_map[country_id]
        return min(1.5, 1.0 + (profile.logistics or 0.0) / 200.0)
    return 1.0


def yearly_infra_tick(country) -> None:
    """Feed hospitals/schools into health/education indices (once per year).

    Uses the in-memory approach: Infrastructure profile is expected to be
    available via country attributes or passed through the map. The
    Infrastructure profile should have been loaded alongside the country
    at tick start and stored in the country_map dict.
    """
    # Try to get infrastructure from country's related attributes
    # In the in-memory snapshot pattern, infrastructure profiles are
    # accessed via the country_map dict or pre-loaded on the country object
    profile = getattr(country, "infrastructure", None)
    if profile is None:
        return
    health_delta = min(2.0, (profile.hospitals or 0.0) * 0.05)
    education_delta = min(2.0, (profile.schools or 0.0) * 0.05)
    country.health_index = min(100.0, max(0.0, (country.health_index or 0.0) + health_delta))
    country.education_index = min(100.0, max(0.0, (country.education_index or 0.0) + education_delta))
