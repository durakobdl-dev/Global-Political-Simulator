"""Bilateral diplomacy — relations, treaties, sanctions, alliances.

Pure service functions over a SQLAlchemy session. All score changes are
clamped to [-100, 100]. ``drift`` applies mean reversion toward each
relation's baseline once per tick.
"""
from __future__ import annotations

from app.models.diplomacy import BilateralRelation, Alliance

# Reaction deltas by event payload type
_REACTIONS = {
    "war": -50.0,
    "assassination": -30.0,
    "trade_agreement": 20.0,
}

DEFAULT_TARIFF = 0.05
AGREEMENT_TARIFF = 0.025
SANCTION_FACTOR = 0.2


def _clamp(score: float) -> float:
    return max(-100.0, min(100.0, float(score)))


def _canonical(a_id: str, b_id: str) -> tuple:
    return (a_id, b_id) if a_id < b_id else (b_id, a_id)


def get_relation(session, a_id: str, b_id: str) -> BilateralRelation:
    """Get-or-create the canonical relation row for an unordered pair."""
    if a_id == b_id:
        raise ValueError("relation between a country and itself is undefined")
    aa, bb = _canonical(a_id, b_id)
    rel = (session.query(BilateralRelation)
           .filter_by(a_id=aa, b_id=bb).one_or_none())
    if rel is None:
        rel = BilateralRelation(a_id=aa, b_id=bb)
        session.add(rel)
    session.flush()
    return rel


def set_relation(world, a_id: str, b_id: str, score: float = 0.0,
                power_ratio: float | None = None) -> BilateralRelation:
    """Test/setup helper: create a relation on the world session and set
    its score (and optionally the stored power ratio) directly."""
    rel = get_relation(world.session, a_id, b_id)
    rel.score = _clamp(score)
    if power_ratio is not None:
        rel.power_ratio = float(power_ratio)
    world.session.flush()
    return rel


def react_to_event(session, relation: BilateralRelation,
                   event) -> BilateralRelation:
    """Apply the reaction delta for ``event.payload['type']``."""
    ptype = (event.payload or {}).get("type", "")
    delta = _REACTIONS.get(ptype)
    if delta is None:
        return relation
    relation.score = _clamp(relation.score + delta)
    if ptype == "war":
        relation.at_war = True
    if ptype == "trade_agreement":
        relation.trade_agreement = True
    session.flush()
    return relation


def drift_from_map(rel_map: dict) -> None:
    """Mean reversion once per tick using an in-memory rel_map.

    rel_map keys are canonical (a<b) tuples mapping to BilateralRelation
    objects. This avoids a full session.query() every tick.
    """
    for rel in rel_map.values():
        rel.score = _clamp(rel.score + (rel.baseline - rel.score) * 0.01)


def drift(session) -> None:
    """Mean reversion once per tick: score += (baseline - score) * 0.01."""
    for rel in session.query(BilateralRelation).all():
        rel.score = _clamp(rel.score + (rel.baseline - rel.score) * 0.01)
    session.flush()


def sign_treaty(session, a_id: str, b_id: str, kind: str = "treaty",
                day: int = 0) -> BilateralRelation:
    """Mutual +20 score; ``kind='trade'`` sets the trade-agreement flag,
    which halves the effective tariff between the pair."""
    rel = get_relation(session, a_id, b_id)
    rel.score = _clamp(rel.score + 20.0)
    if kind == "trade":
        rel.trade_agreement = True
    session.flush()
    return rel


def impose_sanctions(session, a_id: str, b_id: str, day: int = 0) -> BilateralRelation:
    """Mark the pair sanctioned (bilateral trade volume x 0.2) and -40 score."""
    rel = get_relation(session, a_id, b_id)
    rel.sanctions = True
    rel.score = _clamp(rel.score - 40.0)
    session.flush()
    return rel


def declare_war_from_map(rel_map: dict, a_id: str, b_id: str, day: int = 0, session=None) -> BilateralRelation:
    """Set the at-war flag using an in-memory rel_map.

    rel_map keys are canonical (a<b) tuples. This avoids a session.query()
    every tick."""
    aa, bb = _canonical(a_id, b_id)
    rel = rel_map.get((aa, bb)) or rel_map.get((bb, aa))
    if rel is None:
        rel = BilateralRelation(a_id=aa, b_id=bb)
        rel_map[(aa, bb)] = rel
    react_to_event(session, rel, _WarEvent())
    return rel


def declare_war(session, a_id: str, b_id: str, day: int = 0) -> BilateralRelation:
    """Set the at-war flag and apply the -50 war reaction."""
    rel = get_relation(session, a_id, b_id)
    react_to_event(session, rel, _WarEvent())
    session.flush()
    return rel


class _WarEvent:
    """Minimal event shape consumed by ``react_to_event``."""
    payload = {"type": "war"}


def trade_flags(session, a_id: str, b_id: str) -> tuple:
    """Effective (tariff, sanctioned) pair for the trade engine.

    No relation row -> default tariff; trade agreement -> halved tariff;
    sanctions -> default tariff plus the 0.2x volume factor flag.
    """
    aa, bb = _canonical(a_id, b_id)
    rel = (session.query(BilateralRelation)
           .filter_by(a_id=aa, b_id=bb).one_or_none())
    if rel is None:
        return DEFAULT_TARIFF, False
    tariff = AGREEMENT_TARIFF if rel.trade_agreement else DEFAULT_TARIFF
    return tariff, bool(rel.sanctions)


def form_alliance(session, country_ids: list, day: int = 0,
                  name: str = "") -> Alliance:
    """Create a multilateral alliance: >= 3 distinct countries and every
    pair score >= 60. Marks all pair relations allied."""
    ids = sorted(set(country_ids))
    if len(ids) < 3:
        raise ValueError("an alliance needs at least 3 countries")
    for i, x in enumerate(ids):
        for y in ids[i + 1:]:
            rel = get_relation(session, x, y)
            if rel.score < 60:
                raise ValueError(
                    f"alliance requires score >= 60 between {x} and {y} "
                    f"(got {rel.score})")
            rel.allies = True
    al = Alliance(name=name or f"Alliance {len(ids)}",
                  country_ids=ids, formed_day=day)
    session.add(al)
    session.flush()
    return al
