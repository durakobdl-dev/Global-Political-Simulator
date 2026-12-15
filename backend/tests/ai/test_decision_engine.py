"""Tests for the deterministic rule-based AI decision engine (Phase 11.3)."""
from app.models.country import Country
from app.services.diplomacy.relations import set_relation
from app.services.ai.decision_engine import AIDecisionEngine


def _seed(db, *ids):
    for cid in ids:
        db.add(Country(id=cid, name=cid, gdp_usd=1.0e12))
    db.flush()


def test_ai_decision_deterministic(db_session, world):
    _seed(db_session, "RU")
    e1, e2 = AIDecisionEngine(world, "W1"), AIDecisionEngine(world, "W1")
    p = "war"
    assert e1.decide(world.get("RU"), p, 42) == e2.decide(world.get("RU"), p, 42)


def test_war_rule_triggers(db_session, world):
    _seed(db_session, "RU", "PL")
    set_relation(world, "RU", "PL", score=-80, power_ratio=2.0)
    assert AIDecisionEngine(world, "W1").decide(world.get("RU"), "war", 42).action == "declare_war"


def test_no_war_when_ratio_too_low(db_session, world):
    _seed(db_session, "RU", "PL")
    set_relation(world, "RU", "PL", score=-80, power_ratio=1.0)
    assert AIDecisionEngine(world, "W1").decide(world.get("RU"), "war", 42).action == "stand_by"


def test_no_war_when_relations_friendly(db_session, world):
    _seed(db_session, "RU", "PL")
    set_relation(world, "RU", "PL", score=50.0, power_ratio=2.0)
    assert AIDecisionEngine(world, "W1").decide(world.get("RU"), "war", 42).action == "stand_by"
