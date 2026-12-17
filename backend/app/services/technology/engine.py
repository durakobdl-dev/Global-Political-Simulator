"""Technology engine — R&D investment drives per-country tech levels.

Each country has a set of named research domains (Technology rows). Investing
R&D budget converts into research points; crossing a deterministic threshold
advances the domain's level. Tech multiplier = 1 + 0.02 * sum(levels),
capped per development band (convergence, see TECH_CAP_DEVELOPED/
DEVELOPING), and feeds compute_gdp each tick.

Modified for in-memory usage: accepts country_map dict instead of session.
Provides backward-compatible session-based fallback.
"""
from __future__ import annotations

import math

from sqlalchemy.orm import Session

from app.models.technology import Technology


# Research point threshold to reach level L from L-1 (deterministic curve).
def _threshold(level: int) -> float:
    # level 1 needs 1e9, grows ~1.5x each level (deterministic).
    return 1e9 * (1.5 ** max(0, level))


# GDP growth calibration (DECISIONS.md, next-phase task 4): the tech
# multiplier's ceiling is wealth-dependent (economic convergence), read
# from the seed's gdp_per_capita_usd column — a deterministic, feedback-free
# band split. Developed economies (gdp_pp >= 15k, matching the seed's
# sector bands) cap at +4%/yr (target 2-5%); developing cap at +12%/yr
# (target 10-15%). Without this, every country hits the flat 1.5 cap in
# ~30 ticks and stays there: +50%/yr for everyone, all year.
TECH_CAP_DEVELOPED = 1.04
TECH_CAP_DEVELOPING = 1.12
TECH_CAP_BAND_GDP_PP = 15_000.0


def _tech_cap(country) -> float:
    gdp_pp = getattr(country, "gdp_per_capita_usd", None) or 0.0
    if gdp_pp >= TECH_CAP_BAND_GDP_PP:
        return TECH_CAP_DEVELOPED
    return TECH_CAP_DEVELOPING


def _domains_from_map(country_id: str, country_map: dict) -> list:
    """Retrieve Technology domains for a country from the in-memory country_map.

    Looks through all country entries in the map to find ones matching
    the given country_id, since the map is keyed by country ID strings."""
    for c in country_map.values():
        if c.id == country_id:
            return getattr(c, "technology_domains", [])
    return []


def _ensure_domains(country, session: Session) -> list:
    """Ensure a country has Technology domains; create baseline if needed."""
    domains = session.query(Technology).filter_by(country_id=country.id).all()
    if not domains:
        # seed a small set of baseline domains so R&D always has somewhere to go
        for name in ("industry", "services", "agriculture", "energy"):
            session.add(Technology(country_id=country.id, name=name, level=0, research_points=0.0))
        session.flush()
        domains = session.query(Technology).filter_by(country_id=country.id).all()
    return domains


def invest_rd(country, rd_share: float = 0.0, country_map: dict = None, session: "Session" = None) -> float:
    """Invest a fraction of the country's budget into R&D.

    Returns total research points added this call. Side effect: advances
    domain levels when research_points crosses thresholds.

    Uses in-memory country_map dict if provided; otherwise falls back to
    session-based domain lookup and creation.

    Args:
        country: Country object
        rd_share: fraction of budget to invest
        country_map: in-memory dict of Country objects keyed by country_id
        session: SQLAlchemy Session for fallback (optional if country_map provided)
    """
    if country_map is not None:
        # Try in-memory path first
        domains = _domains_from_map(country.id, country_map)
        if domains:
            gdp = country.gdp_usd or 0.0
            budget = country.gov_budget_usd or (0.2 * gdp)
            rd_budget = budget * rd_share
            efficiency = 1.0
            points = rd_budget * efficiency
            # distribute points across domains deterministically (round-robin by level)
            if domains:
                per = points / len(domains)
                for d in domains:
                    d.research_points = (d.research_points or 0.0) + per
                    # advance levels while threshold crossed
                    while d.research_points >= _threshold(d.level + 1):
                        d.research_points -= _threshold(d.level + 1)
                        d.level += 1
            return points
        # Fall through to session-based fallback if no in-memory domains found

    # Session-based fallback (original behavior)
    if session is None:
        return 0.0
    gdp = country.gdp_usd or 0.0
    budget = country.gov_budget_usd or (0.2 * gdp)
    rd_budget = budget * rd_share
    efficiency = 1.0
    points = rd_budget * efficiency
    domains = _ensure_domains(country, session)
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


def tech_multiplier(country_id: str, country_map: dict = None) -> float:
    """Compute tech multiplier for a country using the in-memory country_map.

    Tech multiplier = 1 + 0.02 * sum(levels), capped per country by its
    development band (convergence: developed 1.04, developing 1.12).
    Uses in-memory country_map dict instead of session.query."""
    if country_map is None:
        return 1.0
    country = country_map.get(country_id)
    domains = _domains_from_map(country_id, country_map)
    if not domains:
        return 1.0
    total_level = sum(d.level or 0 for d in domains)
    mult = 1.0 + 0.02 * total_level
    cap = _tech_cap(country) if country is not None else TECH_CAP_DEVELOPED
    return min(mult, cap)


def advance_level(domain: Technology) -> None:
    domain.level = (domain.level or 0) + 1
