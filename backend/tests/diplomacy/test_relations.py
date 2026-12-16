"""Tests for bilateral relations, treaties, sanctions (Phase 11.1–11.2)."""
import pytest
from app.models.country import Country
from app.models.diplomacy import BilateralRelation, Alliance
from app.simulation.events.event import GameEvent
from app.services.diplomacy.relations import (
    get_relation, drift, react_to_event, sign_treaty,
    impose_sanctions, declare_war, form_alliance, trade_flags,
)


def _add_country(db, cid, name, gdp=1.0e12):
    c = Country(id=cid, name=name, gdp_usd=gdp)
    db.add(c)
    return c


def test_relation_is_canonical(db_session):
    _add_country(db_session, "US", "USA")
    _add_country(db_session, "CN", "China")
    db_session.flush()
    r1 = get_relation(db_session, "US", "CN")
    r2 = get_relation(db_session, "CN", "US")
    assert r1 is r2
    assert r1.a_id < r1.b_id


def test_relation_reacts_and_clamps(db_session):
    _add_country(db_session, "US", "USA")
    _add_country(db_session, "CN", "China")
    db_session.flush()
    r = get_relation(db_session, "US", "CN")
    r.score = 80
    db_session.flush()

    react_to_event(db_session, r, GameEvent(category="politics", payload={"type": "war"}))
    assert r.score == 30  # 80 - 50

    r.score = -100
    react_to_event(db_session, r, GameEvent(category="politics", payload={"type": "assassination"}))
    assert r.score == -100  # clamped

    r.score = 90
    react_to_event(db_session, r, GameEvent(category="economy", payload={"type": "trade_agreement"}))
    assert r.score == 100  # clamped at upper bound


def test_drift_is_mean_reverting(db_session):
    _add_country(db_session, "US", "USA")
    _add_country(db_session, "CN", "China")
    db_session.flush()
    r = get_relation(db_session, "US", "CN")
    r.score = 80
    r.baseline = 0
    db_session.flush()

    for _ in range(500):
        drift(db_session)
    assert r.score == pytest.approx(80 * 0.99 ** 500, rel=1e-2)
    assert -100 <= r.score <= 100


def test_sign_treaty_boosts_score_and_flags_trade(db_session):
    _add_country(db_session, "US", "USA")
    _add_country(db_session, "FR", "France")
    db_session.flush()
    r = get_relation(db_session, "US", "FR")
    r.score = 10
    db_session.flush()

    sign_treaty(db_session, "US", "FR", kind="trade")
    assert r.score == 30
    assert r.trade_agreement is True


def test_trade_flags_default_treaty_and_sanctions(db_session):
    _add_country(db_session, "US", "USA")
    _add_country(db_session, "FR", "France")
    _add_country(db_session, "RU", "Russia")
    db_session.flush()

    # default: no relation row -> default tariff, no sanctions
    assert trade_flags(db_session, "US", "FR") == (0.05, False)

    sign_treaty(db_session, "US", "FR", kind="trade")
    assert trade_flags(db_session, "US", "FR") == (0.025, False)  # halved tariff

    impose_sanctions(db_session, "US", "RU")
    assert trade_flags(db_session, "US", "RU") == (0.05, True)


def test_impose_sanctions_penalizes_relation_and_trade(db_session):
    a = _add_country(db_session, "US", "USA", gdp=6.4e12)
    b = _add_country(db_session, "RU", "Russia", gdp=1.0e12)
    db_session.flush()

    from app.services.diplomacy.relations import get_relation, impose_sanctions
    from app.services.economy.trade import apply_trade, trade_flags_from_map

    # First: apply trade WITHOUT rel_map (uses session)
    apply_trade(a, [b])
    base = a.trade_balance
    assert base > 0

    # Now: impose sanctions and rebuild rel_map to include updated relation
    from app.models.diplomacy import BilateralRelation
    r = impose_sanctions(db_session, "US", "RU")
    assert r.sanctions is True
    assert r.score == -40
    db_session.flush()

    # Rebuild rel_map AFTER imposing sanctions (game_world does this at tick start)
    all_rels = db_session.query(BilateralRelation).all()
    rel_map = {(r.a_id, r.b_id) if r.a_id < r.b_id else (r.b_id, r.a_id): r
               for r in all_rels}

    # Second: apply trade WITH rel_map (checks sanctions)
    apply_trade(a, [b], rel_map=rel_map)
    delta = a.trade_balance - base
    assert delta < base * 0.25  # sanctioned volume ~0.2x


def test_declare_war_sets_flag_and_penalizes(db_session):
    _add_country(db_session, "US", "USA")
    _add_country(db_session, "RU", "Russia")
    db_session.flush()
    r = get_relation(db_session, "US", "RU")
    r.score = 50
    db_session.flush()

    declare_war(db_session, "US", "RU")
    assert r.at_war is True
    assert r.score == 0  # 50 - 50


def test_alliance_needs_three_countries_and_scores(db_session):
    for cid, name in (("US", "USA"), ("DE", "Germany"), ("FR", "France"), ("IT", "Italy")):
        _add_country(db_session, cid, name)
    db_session.flush()
    for x, y, s in (("US", "DE", 70), ("US", "FR", 70), ("DE", "FR", 70), ("US", "IT", 10)):
        r = get_relation(db_session, x, y)
        r.score = s
    db_session.flush()

    al = form_alliance(db_session, ["US", "DE", "FR"], day=365)
    assert al.country_ids == ["DE", "FR", "US"]  # stored sorted
    assert get_relation(db_session, "US", "DE").allies is True
    assert get_relation(db_session, "DE", "FR").allies is True

    with pytest.raises(ValueError):
        form_alliance(db_session, ["US", "DE", "IT"], day=365)  # US-IT score 10 < 60


def test_game_world_diplomacy_tick_runs_drift_and_ai_war(db_session, world):
    _add_country(db_session, "RU", "Russia")
    _add_country(db_session, "PL", "Poland")
    db_session.flush()
    r = get_relation(db_session, "RU", "PL")
    r.score = -80
    # power_ratio is stored canonically as b_id/a_id (here RU/PL = 0.5,
    # i.e. PL is 2x stronger -> PL's perspective ratio is 2.0 > 1.3)
    r.power_ratio = 0.5
    db_session.flush()

    # Build rel_map/country_map for the in-memory tick
    from app.models.country import Country
    from app.models.diplomacy import BilateralRelation
    all_rels = db_session.query(BilateralRelation).all()
    rel_map = {(r.a_id, r.b_id) if r.a_id < r.b_id else (r.b_id, r.a_id): r
               for r in all_rels}
    all_coun = db_session.query(Country).all()
    country_map = {c.id: c for c in all_coun}

    world.run_diplomacy_tick(rel_map, country_map)

    r = get_relation(db_session, "RU", "PL")
    assert r.at_war is True
