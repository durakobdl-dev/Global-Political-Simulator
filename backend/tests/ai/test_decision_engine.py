"""Tests for the deterministic rule-based AI decision engine (Phase 11.3)."""
from datetime import date
from app.models.country import Country
from app.services.diplomacy.relations import set_relation
from app.services.ai.decision_engine import AIDecisionEngine


def _seed(db, *ids):
    for cid in ids:
        db.add(Country(id=cid, name=cid, gdp_usd=1.0e12))
    db.flush()


def _make_country_map(db_session):
    from app.simulation.world.game_world import GameWorld
    world = GameWorld.from_session(db_session, start_date=date(1991, 1, 1))
    from app.models.diplomacy import BilateralRelation
    all_coun = db_session.query(Country).all()
    all_rels = db_session.query(BilateralRelation).all()
    rel_map = {(r.a_id, r.b_id) if r.a_id < r.b_id else (r.b_id, r.a_id): r
               for r in all_rels}
    rel_map_rev = {(r.b_id, r.a_id) if r.a_id < r.b_id else (r.a_id, r.b_id): r
                   for r in all_rels}
    return {c.id: c for c in all_coun}, rel_map, rel_map_rev, world


def test_ai_decision_deterministic(db_session, world):
    _seed(db_session, "RU")
    country_map, rel_map, _, _ = _make_country_map(db_session)
    e1, e2 = AIDecisionEngine(country_map, rel_map, "W1"), AIDecisionEngine(country_map, rel_map, "W1")
    p = "war"
    assert e1.decide(world.get("RU"), p, 42) == e2.decide(world.get("RU"), p, 42)


def test_war_rule_triggers(db_session, world):
    _seed(db_session, "RU", "PL")
    set_relation(world, "RU", "PL", score=-80, power_ratio=2.0)
    country_map, rel_map, _, _ = _make_country_map(db_session)
    assert AIDecisionEngine(country_map, rel_map, "W1").decide(world.get("RU"), "war", 42).action == "declare_war"


def test_no_war_when_ratio_too_low(db_session, world):
    _seed(db_session, "RU", "PL")
    set_relation(world, "RU", "PL", score=-80, power_ratio=1.0)
    country_map, rel_map, _, _ = _make_country_map(db_session)
    assert AIDecisionEngine(country_map, rel_map, "W1").decide(world.get("RU"), "war", 42).action == "stand_by"


def test_no_war_when_relations_friendly(db_session, world):
    _seed(db_session, "RU", "PL")
    set_relation(world, "RU", "PL", score=50.0, power_ratio=2.0)
    country_map, rel_map, _, _ = _make_country_map(db_session)
    assert AIDecisionEngine(country_map, rel_map, "W1").decide(world.get("RU"), "war", 42).action == "stand_by"
