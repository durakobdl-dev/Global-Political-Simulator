"""Ecology & disaster engine.

Pollution grows with industrial output; clean-tech level reduces it.
``roll_disaster`` uses a seeded RNG: same (seed_base, day) => same outcome.
Event chance = base probability by disaster type x disaster_risk multiplier.
"""
from __future__ import annotations

import hashlib
from sqlalchemy.orm import Session

from app.models.ecology import Ecology
from app.simulation.events.event import GameEvent


def _ensure_profile(country_id: str, session: Session) -> Ecology:
    profile = session.get(Ecology, country_id)
    if profile is None:
        profile = Ecology(country_id=country_id)
        session.add(profile)
        session.flush()
    return profile


def _rng(seed_base: str, day: int) -> float:
    digest = hashlib.sha256(f"disaster:{seed_base}:{day}".encode()).digest()
    return (int.from_bytes(digest[:4], "big") + 1) / (2**32 + 1)


_BASE = {
    "earthquake": 0.01,
    "hurricane": 0.01,
    "pandemic": 0.005,
    "famine": 0.0,  # condition-gated (food_index < 40)
}


def update_pollution(country, session: Session, clean_tech_level: int = 0,
                     profile: Ecology | None = None) -> None:
    """Grow pollution with industrial share; clean tech slows it.

    When ``profile`` is supplied (snapshot pattern) no session.get/flush runs;
    the caller persists it in its tick-end batch commit.
    """
    preloaded = profile is not None
    if not preloaded:
        profile = _ensure_profile(country.id, session)
    sectors = getattr(country, "sectors", None) or {}
    ind = sectors.get("industry")
    industry_share = 0.0
    if ind:
        total = sum(s.output_base for s in sectors.values()) or 1.0
        industry_share = ind.output_base / total
    growth = 0.1 * (1.0 + industry_share * 2.0)
    reduction = 0.005 * max(0, clean_tech_level)
    profile.pollution = max(0.0, (profile.pollution or 0.0) + growth - reduction)
    if not preloaded:
        session.flush()


def roll_disaster(world, day: int = 0, seed_base: str = "",
                  profile: Ecology | None = None):
    """Roll for a disaster in one country (seeded, deterministic).

    Returns a GameEvent or None.

    When ``profile`` is supplied (snapshot pattern) no session.get/flush runs.
    """
    session = world.session
    country_id = seed_base.split(":")[-1] if ":" in seed_base else seed_base
    country = world.get(country_id) if hasattr(world, "get") else None
    if country is None:
        countries = world.all_countries() if hasattr(world, "all_countries") else []
        country = next((c for c in countries if c.id == country_id), None)
    if country is None:
        return None

    if profile is None:
        profile = _ensure_profile(country.id, session)
    risk = profile.disaster_risk or 0.0
    if risk <= 0:
        return None

    # Condition-gated disasters have priority when their condition applies.
    if (country.food_index or 100) < 40:
        if _rng(seed_base, day) < 0.3:
            return GameEvent(
                category="disaster",
                title=f"Famine in {country.id}",
                description="Food index collapsed below 40; famine strikes.",
                day=day, country_id=country.id,
                payload={"type": "famine", "country_id": country.id},
            )
    if (country.health_index or 100) < 35:
        if _rng(seed_base, day) < 0.3:
            return GameEvent(
                category="disaster",
                title=f"Pandemic in {country.id}",
                description="Health index collapsed below 35; pandemic spreads.",
                day=day, country_id=country.id,
                payload={"type": "pandemic", "country_id": country.id},
            )

    draw = _rng(seed_base, day)
    cumulative = 0.0
    for dtype, base in _BASE.items():
        if base <= 0:
            continue
        p = base * risk
        cumulative += p
        if draw < cumulative:
            return GameEvent(
                category="disaster",
                title=f"{dtype.title()} in {country.id}",
                description=f"A {dtype} disaster struck {country.id}.",
                day=day, country_id=country.id,
                payload={"type": dtype, "country_id": country.id},
            )
    return None
