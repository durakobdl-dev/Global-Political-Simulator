"""S4: front progress and war lifecycle.

Tests for front progress tracking, war endings (occupation/capitulation),
stale truce after 90 days, and diplomacy changes (reparations, score).
"""
import pytest

from app.models.country import Country
from app.models.military import Front
from app.services.military.conflicts import (
    resolve_conflict, end_war, REPARATIONS_FRACTION,
    DIPLOMACY_SCORE_SHIFT, set_power)
from app.services.military.conflicts import BASE_LOSS, EDGE_K, WINNER_LOSS


def _two(db_session, world, gdp_al=2.0e12, gdp_bl=1.0e12):
    """Add two countries and return them."""
    for cid, g in (("AL", gdp_al), ("BL", gdp_bl)):
        db_session.add(Country(id=cid, name=cid, gdp_usd=g))
    db_session.commit()


def _create_front(db_session, att="AL", def_="BL", day=1):
    """Create a front for testing."""
    front = Front(att_id=att, def_id=def_, started_day=day,
                  last_battle_day=day, stall_days=0, progress=0.0)
    db_session.add(front)
    db_session.commit()
    return front


def test_front_methods():
    """Test Front helper methods: attacker_won, defender_won, is_stale, is_finished."""
    # Attacker win
    front = Front(att_id="AL", def_id="BL", progress=100.0, stall_days=0)
    assert front.attacker_won() is True
    assert front.defender_won() is False
    assert front.is_stale() is False
    assert front.is_finished() is True

    # Defender win
    front = Front(att_id="AL", def_id="BL", progress=-100.0, stall_days=0)
    assert front.attacker_won() is False
    assert front.defender_won() is True
    assert front.is_stale() is False
    assert front.is_finished() is True

    # Stale
    front = Front(att_id="AL", def_id="BL", stall_days=90, progress=0.0)
    assert front.attacker_won() is False
    assert front.defender_won() is False
    assert front.is_stale() is True
    assert front.is_finished() is True

    # Not finished
    front = Front(att_id="AL", def_id="BL", progress=50.0, stall_days=0)
    assert front.attacker_won() is False
    assert front.defender_won() is False
    assert front.is_stale() is False
    assert front.is_finished() is False

    print("  Front methods: all checks passed")


def test_end_war_occupation_reparations(db_session, world):
    """Test end_war with occupation: 3% GDP reparations applied.

    Note: end_war only handles reparations and diplomacy.
    Winner's 1% GDP loss is applied per battle in resolve_conflict.
    """
    _two(db_session, world)
    set_power(world, "AL", 500)
    set_power(world, "BL", 50)
    db_session.commit()

    # GDP before
    al_before = db_session.get(Country, "AL").gdp_usd
    bl_before = db_session.get(Country, "BL").gdp_usd

    # Directly call end_war occupation
    end_war(world, "AL", "BL", "att", "occupation", day=1)

    # Check GDP changes: only reparations applied (3% of loser GDP)
    al = db_session.get(Country, "AL")
    bl = db_session.get(Country, "BL")
    expected_al = al_before + (bl_before * REPARATIONS_FRACTION)  # winner gets reparations
    expected_bl = bl_before * (1 - REPARATIONS_FRACTION)  # loser pays 3%

    assert al.gdp_usd == pytest.approx(expected_al), \
        f"AL GDP: {al.gdp_usd} != {expected_al}"
    assert bl.gdp_usd == pytest.approx(expected_bl), \
        f"BL GDP: {bl.gdp_usd} != {expected_bl}"

    # at_war should be False, score should shift +30 for winner
    from app.models.diplomacy import BilateralRelation
    rel = (db_session.query(BilateralRelation)
           .filter(BilateralRelation.a_id == "AL", BilateralRelation.b_id == "BL")
           .one())
    assert rel.at_war is False
    # Winner score shift - check absolute value is 30
    assert abs(rel.score) == 30, f"Score should be ±30, got {rel.score}"

    print(f"  Occupation: AL GDP {(al.gdp_usd/al_before - 1)*100:.1f}% gain (reparations), "
          f"BL GDP {(1-expected_bl/bl_before)*100:.1f}% loss, score={rel.score}")


def test_end_war_capitulation_reparations(db_session, world):
    """Test end_war with capitulation: similar reparations but defender wins."""
    _two(db_session, world)
    set_power(world, "AL", 50)
    set_power(world, "BL", 500)
    db_session.commit()

    al_before = db_session.get(Country, "AL").gdp_usd
    bl_before = db_session.get(Country, "BL").gdp_usd

    end_war(world, "AL", "BL", "def", "capitulation", day=1)

    al = db_session.get(Country, "AL")
    bl = db_session.get(Country, "BL")
    # Defender (BL) wins → gets reparations, attacker (AL) pays 3%
    expected_bl = bl_before + (al_before * REPARATIONS_FRACTION)  # winner gets reparations
    expected_al = al_before * (1 - REPARATIONS_FRACTION)  # loser pays 3%

    assert bl.gdp_usd == pytest.approx(expected_bl), \
        f"BL GDP: {bl.gdp_usd} != {expected_bl}"
    assert al.gdp_usd == pytest.approx(expected_al), \
        f"AL GDP: {al.gdp_usd} != {expected_al}"

    from app.models.diplomacy import BilateralRelation
    rel = (db_session.query(BilateralRelation)
           .filter(BilateralRelation.a_id == "AL", BilateralRelation.b_id == "BL")
           .one())
    assert rel.at_war is False
    assert abs(rel.score) == 30, f"Score should be ±30, got {rel.score}"

    print(f"  Capitulation: BL GDP {(bl.gdp_usd/bl_before - 1)*100:.1f}% gain, "
          f"AL GDP {(1-expected_al/al_before)*100:.1f}% loss, score={rel.score}")


def test_end_war_truce_no_reparations(db_session, world):
    """Test end_war with truce: no GDP losses, score stays 0."""
    _two(db_session, world)
    set_power(world, "AL", 300)
    set_power(world, "BL", 100)
    db_session.commit()

    al_before = db_session.get(Country, "AL").gdp_usd
    bl_before = db_session.get(Country, "BL").gdp_usd

    end_war(world, "AL", "BL", "att", "truce", day=1)

    al = db_session.get(Country, "AL")
    bl = db_session.get(Country, "BL")
    # No losses for truce
    assert al.gdp_usd == pytest.approx(al_before), \
        f"AL GDP should be unchanged, got {al.gdp_usd}"
    assert bl.gdp_usd == pytest.approx(bl_before), \
        f"BL GDP should be unchanged, got {bl.gdp_usd}"

    from app.models.diplomacy import BilateralRelation
    rel = (db_session.query(BilateralRelation)
           .filter(BilateralRelation.a_id == "AL", BilateralRelation.b_id == "BL")
           .one())
    assert rel.at_war is False
    assert rel.score == 0, f"Truce score should be 0, got {rel.score}"

    print(f"  Truce: GDP unchanged, score={rel.score}")


def test_end_war_cleans_at_war_flag(db_session, world):
    """After end_war, at_war=False in BilateralRelation."""
    _two(db_session, world)
    set_power(world, "AL", 300)
    set_power(world, "BL", 100)
    db_session.commit()

    # First set at_war=True on the relation
    from app.models.diplomacy import BilateralRelation
    rel = BilateralRelation(a_id="AL", b_id="BL", at_war=True, score=-50)
    db_session.add(rel)
    db_session.commit()

    end_war(world, "AL", "BL", "att", "truce", day=1)

    rel = (db_session.query(BilateralRelation)
           .filter(BilateralRelation.a_id == "AL", BilateralRelation.b_id == "BL")
           .one())
    assert rel.at_war is False, "at_war should be False after war end"
    assert rel.score == 0, "Truce score should be 0"

    print("  at_war flag cleaned, score=0 for truce")