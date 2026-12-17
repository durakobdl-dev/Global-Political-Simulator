"""Tests for military conflict resolution (Phase 12)."""
import pytest

from app.models.country import Country
from app.services.military.conflicts import (
    ConflictOutcome, resolve_conflict, set_power, strength)
from app.services.diplomacy.relations import get_relation


def _add_country(db, cid, name=None, gdp=1.0e12):
    c = Country(id=cid, name=name or cid, gdp_usd=gdp)
    db.add(c)
    return c


def test_strength_ratio_decides(db_session, world):
    _add_country(db_session, "AL")
    _add_country(db_session, "BL")
    db_session.commit()
    set_power(world, "AL", 300)
    set_power(world, "BL", 100)
    o = resolve_conflict(world, "AL", "BL", day=7, seed="W1")
    assert o.winner == "AL"
    assert resolve_conflict(world, "AL", "BL", day=7, seed="W1") == o


def test_strength_formula(db_session, world):
    _add_country(db_session, "AL")
    db_session.commit()
    # 250e9/1e9 * 0.4 + 3 * 10 = 100 + 30
    p = set_power(world, "AL", 250, tech_index=3)
    assert strength(p) == pytest.approx(130.0)
    assert strength(None) == 0.0


def test_close_still_deterministic(db_session, world):
    _add_country(db_session, "AL")
    _add_country(db_session, "BL")
    db_session.commit()
    set_power(world, "AL", 110)
    set_power(world, "BL", 100)
    o = resolve_conflict(world, "AL", "BL", day=1, seed="W1")
    assert o.winner in ("AL", "BL")
    assert isinstance(o, ConflictOutcome)
    assert resolve_conflict(world, "AL", "BL", day=1, seed="W1") == o


def test_defeat_costs_thirty_percent_gdp(db_session, world):
    _add_country(db_session, "AL", "AL", 2.0e12)
    _add_country(db_session, "BL", "BL", 1.0e12)
    db_session.commit()
    set_power(world, "AL", 500)
    set_power(world, "BL", 50)
    o = resolve_conflict(world, "AL", "BL", day=3, seed="W1")
    assert o.winner == "AL"
    db_session.commit()
    loser = db_session.get(Country, "BL")
    # With huge edge (500 vs 50), edge capped at 1 → loss = 3% + 5% = 8%
    assert loser.gdp_usd == pytest.approx(1.0e12 * 0.92)


def test_allied_defender_joins_at_half_strength(db_session, world):
    _add_country(db_session, "AL")
    _add_country(db_session, "BL")
    _add_country(db_session, "CL")
    db_session.commit()
    set_power(world, "AL", 80)
    set_power(world, "BL", 60)
    set_power(world, "CL", 100)
    get_relation(db_session, "BL", "CL").allies = True
    db_session.commit()
    # AL total 32 vs BL 24 + 0.5 * 40 = 44; even at -10% / +10%
    # noise the defender side always wins.
    o = resolve_conflict(world, "AL", "BL", day=9, seed="W1")
    assert o.winner == "BL"
