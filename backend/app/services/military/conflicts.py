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
from app.models.military import MilitaryPower, Front
from app.simulation.events.event import GameEvent

NOISE_RANGE = 0.1
ALLY_JOIN_FACTOR = 0.5

# Battle loss formula constants (Phase 12):
# loser loses: BASE_LOSS + EDGE_K * min(edge, 1) of GDP
# winner loses: WINNER_LOSS of GDP (flat, regardless of edge)
BASE_LOSS = 0.03   # 3% base loss for loser
EDGE_K = 0.05      # edge coefficient (5%)
WINNER_LOSS = 0.01 # flat 1% GDP loss for winner per battle

# Front progress step per battle (Phase 12): base move + edge modifier.
# edge ∈ [0,1], so total delta per battle = FRONT_PROGRESS_STEP + edge.
# Calibrated so 100 progress -> 60-150 days (2-5 month corridor) at
# WAR_RESOLUTION_COOLDOWN_DAYS=7: 100/10 = 10 battles x 7d = 70d average
# scenario; decisive (edge~0.95) is ~9 battles = 63d. Jitter/sub-threshold
# crossings add 1-2 battles without leaving the corridor.
FRONT_PROGRESS_STEP = 10.0


@dataclass(frozen=True)
class ConflictOutcome:
    """Result of a battle between two sides (allies folded into defender)."""
    winner: str
    att_effective: float
    def_effective: float
    day: int
    losers_loss_frac: float
    edge: float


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
    """Settle one battle. Mutates state: loser loses GDP per progressive formula.

    The winner is the side with higher effective strength (jittered noise
    in [-10%, +10%]). The loser loses:
        loss_frac = BASE_LOSS + EDGE_K * min(edge, 1)
    where edge = (S_win / S_lose) - 1  (>= 0).
    The winner always loses a flat WINNER_LOSS GDP per battle regardless
    of edge. Allied defenders (Phase 11 ``allies`` flag) join the
    defender side at 0.5x their strength. Deterministic for a given
    (att, def_, day, seed).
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

    # --- compute losses ---
    # loser: progressive loss based on edge
    att_lose = _side_strength(session, att)
    def_lose = _side_strength(session, def_)
    if winner == att:
        # att won, def_ lost
        S_win, S_lose = att_lose, def_lose
    else:
        # def_ won, att lost
        S_win, S_lose = def_lose, att_lose

    edge = (S_win / S_lose - 1.0) if S_lose > 0 else 1.0
    edge = max(0.0, min(edge, 1.0))  # clamp to [0, 1]
    loss_frac = BASE_LOSS + EDGE_K * edge

    c = session.get(Country, loser)
    if c is not None:
        c.gdp_usd = (c.gdp_usd or 0.0) * (1.0 - loss_frac)

    # winner: always flat 1% GDP loss per battle
    cw = session.get(Country, winner)
    if cw is not None:
        cw.gdp_usd = (cw.gdp_usd or 0.0) * (1.0 - WINNER_LOSS)

    session.flush()

    return ConflictOutcome(winner=winner, att_effective=att_eff,
                          def_effective=def_eff, day=day,
                          losers_loss_frac=loss_frac, edge=edge)


# --- War lifecycle ----------------------------------------------------

REPARATIONS_FRACTION = 0.03  # 3% of loser GDP
DIPLOMACY_SCORE_SHIFT = 30   # winner +30, loser -30


def _get_or_create_front(session, att: str, def_: str, day: int) -> Front:
    """Get existing front or create new one for (att, def_) pair."""
    from app.models.military import Front
    front = (session.query(Front)
             .filter(Front.att_id == att, Front.def_id == def_)
             .one_or_none())
    if front is None:
        front = Front(att_id=att, def_id=def_, started_day=day,
                      last_battle_day=day, progress=0.0, stall_days=0)
        session.add(front)
        session.flush()
    return front


def end_war(world, att: str, def_: str, winner: str, reason: str, day: int) -> None:
    """End war between att and def_, apply reparations and diplomacy changes.

    Args:
        world: GameWorld instance
        att: attacker country id
        def_: defender country id
        winner: 'att' or 'def'
        reason: 'occupation' | 'capitulation' | 'truce'
        day: current day
    """
    session = world.session
    from app.models.diplomacy import BilateralRelation

    # Determine actual winner and loser based on the flag ('att' or 'def')
    if winner == "att":
        actual_winner_id = att
        loser_id = def_
    elif winner == "def":
        actual_winner_id = def_
        loser_id = att
    else:
        raise ValueError("winner must be 'att' or 'def'")

    # Reparations: loser pays 3% of GDP to winner (except truce)
    if reason != "truce":
        loser_country = session.get(Country, loser_id)
        winner_country = session.get(Country, actual_winner_id)
        if loser_country and winner_country:
            reparations = (loser_country.gdp_usd or 0.0) * REPARATIONS_FRACTION
            loser_country.gdp_usd = (loser_country.gdp_usd or 0.0) - reparations
            winner_country.gdp_usd = (winner_country.gdp_usd or 0.0) + reparations

    # Diplomacy: reset at_war, shift score
    rel = (session.query(BilateralRelation)
           .filter(BilateralRelation.a_id == att, BilateralRelation.b_id == def_)
           .one_or_none())
    if rel is None:
        rel = (session.query(BilateralRelation)
               .filter(BilateralRelation.a_id == def_, BilateralRelation.b_id == att)
               .one_or_none())
    if rel is None:
        # Create relation if doesn't exist
        rel = BilateralRelation(a_id=att, b_id=def_, at_war=True, score=0)
        session.add(rel)
        session.flush()

    rel.at_war = False
    # Re-anchor the drift baseline to 0 (peace) after any ending so
    # mean reversion cannot drag the pair back through the war
    # threshold: endless re-war flows are impossible by construction.
    rel.baseline = 0.0
    if reason != "truce":
        if winner == att:
            rel.score = min(100, 0.0 + DIPLOMACY_SCORE_SHIFT)
        else:
            rel.score = max(-100, 0.0 - DIPLOMACY_SCORE_SHIFT)
    else:
        # Truce: neutral, no score memory
        rel.score = 0.0

    # Delete front
    front = (session.query(Front)
             .filter(Front.att_id == att, Front.def_id == def_)
             .one_or_none())
    if front is not None:
        session.delete(front)

    session.flush()

    # Emit event
    ev = GameEvent(
        category="military",
        title=f"War ended: {winner} won by {reason}",
        description=f"{att} vs {def_} ended on day {day}: {reason}.",
        day=day, country_id=winner,
        payload={"type": "war_end", "attacker_id": att,
                 "defender_id": def_, "winner_id": winner, "reason": reason}
    )
    world.bus.publish(ev)
    world._events.append(ev)
