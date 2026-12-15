"""Military conflict resolution (Phase 12).

Deterministic: the winner is the side with the higher *effective*
strength. Each side's total strength is jittered by seeded noise in
[-10%, +10%] so close wars are decided by the seed, not by luck.
Allied defenders (``allies`` flag from Phase 11) join the defender
side at 0.5x their strength. A defeat costs the loser 30% of GDP
(occupation transfer).
"""
from __future__ import annotations

import random
from dataclasses import dataclass

from app.models.country import Country
from app.models.diplomacy import BilateralRelation
from app.models.military import MilitaryPower

NOISE_RANGE = 0.1
OCCUPATION_GDP_LOSS = 0.3
ALLY_JOIN_FACTOR = 0.5


@dataclass(frozen=True)
class ConflictOutcome:
    """Result of a battle between two sides (allies folded into defender)."""
    winner: str
    att_effective: float
    def_effective: float
    day: int


def strength(power: MilitaryPower | None) -> float:
    """Strength = budget/1e9*0.4 + personnel/1e5*0.3 + tech_index*10."""
    if power is None:
        return 0.0
    return (
        (power.budget_usd or 0.0) / 1e9 * 0.4
        + (power.personnel or 0.0) / 1e5 * 0.3
        + (power.tech_index or 0.0) * 10.0
    )


def _side_strength(session, country_id: str) -> float:
    p = session.query(MilitaryPower).filter_by(id=country_id).one_or_none()
    return strength(p)


def set_power(world, country_id: str, budget: float,
              personnel: float = 0.0, tech_index: float = 0.0) -> MilitaryPower:
    """Test/setup helper: upsert the MilitaryPower row for a country.

    ``budget`` is in *billions* of USD (the spec's pin test passes 300
    for a 300B-dollar military); the column stores raw USD.
    """
    p = world.session.get(MilitaryPower, country_id)
    if p is None:
        p = MilitaryPower(id=country_id)
        world.session.add(p)
    p.budget_usd = float(budget) * 1e9
    p.personnel = float(personnel)
    p.tech_index = float(tech_index)
    world.session.flush()
    return p


def resolve_conflict(world, att: str, def_: str, day: int,
                     seed: str = "W1") -> ConflictOutcome:
    """Settle one battle. Mutates state: the loser loses 30% of GDP.

    Allied defenders (Phase 11 ``allies`` flag) join the defender side
    at ``ALLY_JOIN_FACTOR`` of their strength. Winner ties go to the
    defender. Fully deterministic for a given (att, def_, day, seed).
    """
    if att == def_:
        raise ValueError("a country cannot attack itself")
    session = world.session
    rng = random.Random(f"{seed}:{att}:{def_}:{day}")

    att_total = _side_strength(session, att)
    def_total = _side_strength(session, def_)
    for rel in (session.query(BilateralRelation)
                .filter(BilateralRelation.allies.is_(True))
                .all()):
        if rel.a_id == def_:
            ally = rel.b_id
        elif rel.b_id == def_:
            ally = rel.a_id
        else:
            continue
        if ally == def_ or ally == att:
            continue
        def_total += _side_strength(session, ally) * ALLY_JOIN_FACTOR

    att_eff = att_total * (1.0 + rng.uniform(-NOISE_RANGE, NOISE_RANGE))
    def_eff = def_total * (1.0 + rng.uniform(-NOISE_RANGE, NOISE_RANGE))

    winner = att if att_eff > def_eff else def_
    loser = def_ if winner == att else att
    c = session.get(Country, loser)
    if c is not None:
        c.gdp_usd = (c.gdp_usd or 0.0) * (1.0 - OCCUPATION_GDP_LOSS)
    session.flush()

    return ConflictOutcome(winner=winner, att_effective=att_eff,
                          def_effective=def_eff, day=day)
