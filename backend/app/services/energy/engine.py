"""Energy balance engine.

Compares a country's generation capacity against demand; on deficit emits a
blackout event and raises the price index (deterministic). No GDP mutation here
to keep the subsystem isolated — later phases can hook GDP −5%.
"""
from __future__ import annotations

from sqlalchemy.orm import Session

from app.models.energy import EnergyProfile
from app.simulation.events.event import GameEvent


def _ensure_profile(country_id: str, session: Session) -> EnergyProfile:
    profile = session.get(EnergyProfile, country_id)
    if profile is None:
        profile = EnergyProfile(country_id=country_id)
        session.add(profile)
        session.flush()
    return profile


def balance_energy(session: Session, country_id: str, profile: EnergyProfile | None = None):
    """Compute energy balance for a country.

    Returns a list of GameEvent. On demand > capacity: a blackout event and
    price_index rises by 10% (bounded at +50% per call). No side effects on
    GDP so the economy pin stays intact.

    When ``profile`` is supplied (snapshot pattern) no session.get/flush runs;
    the caller persists the object in its tick-end batch commit.
    """
    preloaded = profile is not None
    if not preloaded:
        profile = _ensure_profile(country_id, session)
    demand = profile.demand_tw or 0.0
    capacity = profile.capacity_tw or 0.0
    events = []
    if demand > capacity:
        deficit = demand - capacity
        profile.price_index = min((profile.price_index or 1.0) * 1.1, 1.5)
        events.append(
            GameEvent(
                category="energy",
                title=f"Energy deficit in {country_id}",
                description=(
                    f"Demand {demand:.1f} TW exceeds capacity {capacity:.1f} TW "
                    f"(deficit {deficit:.1f} TW)."
                ),
                country_id=country_id,
                payload={"type": "blackout", "country_id": country_id,
                         "deficit_tw": deficit},
            )
        )
    else:
        # slow price recovery toward baseline when in surplus
        profile.price_index = max((profile.price_index or 1.0) * 0.95, 1.0)
    if not preloaded:
        session.flush()
    return events
