"""Regions engine — deterministic allocation + unrest → country aggregate.

Allocation: region count derives from a hash of the country id (2–6),
weights are normalised pseudorandom values from the same hash stream so the
split is identical on every call for the same country.

Unrest: a region with ``unrest > 70`` emits a ``regions`` event and the
country aggregate takes a bounded deterministic penalty
(``delta = min(0.02 * (unrest - 70) / 30, 0.02)`` of GDP, capped).
"""
import hashlib

from sqlalchemy.orm import Session

from app.models.region import Region
from app.simulation.events.event import GameEvent

UNREST_THRESHOLD = 70.0


def _rng_stream(country_id: str):
    """Deterministic float stream in (0, 1] from a hash of the country id."""
    counter = 0
    while True:
        digest = hashlib.sha256(f"regions:{country_id}:{counter}".encode()).digest()
        counter += 1
        # map 4 bytes → (0, 1]
        value = int.from_bytes(digest[:4], "big")
        yield (value + 1) / (2**32 + 1)


def _region_count(country_id: str) -> int:
    digest = hashlib.sha256(f"regions-count:{country_id}".encode()).digest()
    return 2 + (int.from_bytes(digest[:4], "big") % 5)  # 2..6


def allocate_regions(country, session: Session):
    """Split country population/GDP into 2–6 regions; weights sum to 1.

    Idempotent: existing regions for the country are replaced.
    """
    n = _region_count(country.id)
    stream = _rng_stream(country.id)
    raw_weights = [next(stream) for _ in range(n)]
    total = sum(raw_weights)
    weights = [w / total for w in raw_weights]

    session.query(Region).filter_by(country_id=country.id).delete()
    session.flush()

    regions = []
    remaining_pop = country.population or 0
    for i in range(n):
        weight = weights[i]
        if i == n - 1:
            pop = remaining_pop
        else:
            pop = round(country.population * weight)
            remaining_pop -= pop
        region = Region(
            id=f"{country.id}:{i}",
            country_id=country.id,
            name=f"Region {i + 1}",
            weight=weight,
            population=int(pop),
            gdp_usd=country.gdp_usd * weight,
            development_index=50.0,
            unrest=10.0,
        )
        session.add(region)
        regions.append(region)
    session.flush()
    return regions


def update_region(country, session: Session) -> None:
    """Recompute region GDP from country GDP and current weights."""
    regions = session.query(Region).filter_by(country_id=country.id).all()
    for region in regions:
        delta = (region.development_index - 50.0) / 100.0  # -0.5 .. +0.5
        region.gdp_usd = country.gdp_usd * region.weight * (1.0 + delta)
    session.flush()


def run_regions_tick(country, day: int = 0):
    """Check regions for unrest; emit events and penalise the aggregate.

    Uses in-memory country data; no session queries inside the loop.

    Returns the list of emitted ``GameEvent`` objects.
    """
    # regions data is expected to already be loaded/attached to the country
    # or we query from pre-loaded data. For now, since regions aren't
    # pre-loaded in the map approach, we accept that regions may need
    # their own pre-loading step; this keeps the function signature change minimal.
    # If regions are available on country via getattr:
    regions = getattr(country, "regions", None)
    if regions is None:
        # fallback: return empty (region service can be called with session later)
        return []
    events = []
    max_excess = 0.0
    for region in regions:
        if region.unrest > UNREST_THRESHOLD:
            excess = region.unrest - UNREST_THRESHOLD  # 0..30
            max_excess = max(max_excess, excess)
            events.append(
                GameEvent(
                    category="regions",
                    title=f"Unrest in {region.name or region.id}",
                    description=(
                        f"Unrest level {region.unrest:.0f} in {region.id} exceeds "
                        f"the stability threshold."
                    ),
                    day=day,
                    country_id=country.id,
                    payload={
                        "type": "unrest",
                        "region_id": region.id,
                        "unrest": region.unrest,
                    },
                )
            )
    if events:
        # Bounded deterministic penalty: approval -3..-10, GDP -0.1%..-1%
        approval_delta = min(3.0 + (max_excess / 30.0) * 7.0, 10.0)
        gdp_delta_pct = min(0.001 + (max_excess / 30.0) * 0.009, 0.01)
        country.approval = max(0.0, (country.approval or 50.0) - approval_delta)
        country.gdp_usd = (country.gdp_usd or 0.0) * (1.0 - gdp_delta_pct)
    return events
