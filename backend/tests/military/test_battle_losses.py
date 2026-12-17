"""S3: battle loss formula (replaces the flat 30% occupation loss).

Approved formula (DECISIONS.md review): loser loses
``BASE_LOSS + EDGE_K * min(edge, 1)`` of its GDP where ``edge`` is the
winner's effective strength advantage (S_win/S_lose - 1); the winner
loses a flat ``WINNER_LOSS`` (1%) per battle regardless of edge.
"""
import pytest

from app.models.country import Country
from app.services.military.conflicts import (
    WINNER_LOSS, resolve_conflict, set_power)


def _two(db_session, world, gdp_al=2.0e12, gdp_bl=1.0e12):
    for cid, g in (("AL", gdp_al), ("BL", gdp_bl)):
        db_session.add(Country(id=cid, name=cid, gdp_usd=g))
    db_session.commit()


def test_late_losses_capped(db_session, world):
    """AL strength 200 vs BL 20 -> edge >= 1 -> loser capped at
    BASE + EDGE_K = 8%; winner flat 1%."""
    _two(db_session, world)
    set_power(world, "AL", 500)
    set_power(world, "BL", 50)
    o = resolve_conflict(world, "AL", "BL", day=3, seed="W1")
    db_session.commit()
    bl = db_session.get(Country, "BL")
    al = db_session.get(Country, "AL")
    from app.services.military.conflicts import BASE_LOSS, EDGE_K
    expected_lose = BASE_LOSS + EDGE_K * min(9.0, 1.0)  # 0.03 + 0.05
    assert bl.gdp_usd == pytest.approx(1.0e12 * (1 - expected_lose))
    assert al.gdp_usd == pytest.approx(2.0e12 * (1 - WINNER_LOSS))
    assert o.winner == "AL"


def test_battle_losses_proportional_to_edge(db_session, world):
    """AL 110B vs BL 100B: base strengths 44 vs 40, edge ~0.1 before
    jitter; losses must be small (base 3% + 5%*edge, far below 30%)."""
    _two(db_session, world)
    set_power(world, "AL", 110)
    set_power(world, "BL", 100)
    o = resolve_conflict(world, "AL", "BL", day=1, seed="W1")
    db_session.commit()
    from app.services.military.conflicts import BASE_LOSS, EDGE_K
    winner = o.winner
    loser_id = "BL" if winner == "AL" else "AL"
    gdp = {"AL": 2.0e12, "BL": 1.0e12}
    # edge from effective strengths; with 10% jitter it stays in [~0.01, ~0.19]
    assert o.losers_loss_frac <= BASE_LOSS + EDGE_K, "close battle stays capped"
    assert o.losers_loss_frac >= BASE_LOSS
    loser = db_session.get(Country, loser_id)
    assert loser.gdp_usd == pytest.approx(
        gdp[loser_id] * (1 - o.losers_loss_frac))


def test_battle_losses_deterministic(db_session, world):
    _two(db_session, world)
    set_power(world, "AL", 500)
    set_power(world, "BL", 50)
    db_session.commit()
    o1 = resolve_conflict(world, "AL", "BL", day=3, seed="W1")
    o2 = resolve_conflict(world, "AL", "BL", day=3, seed="W1")
    assert o1.losers_loss_frac == o2.losers_loss_frac


def test_zero_strength_loser_capped(db_session, world):
    """Loser with zero strength must not divide by zero; edge -> cap."""
    _two(db_session, world)
    set_power(world, "AL", 500)
    # BL has no power row -> strength 0
    db_session.commit()
    o = resolve_conflict(world, "AL", "BL", day=3, seed="W1")
    from app.services.military.conflicts import BASE_LOSS, EDGE_K
    assert o.losers_loss_frac == BASE_LOSS + EDGE_K  # edge capped at 1
    assert o.winner == "AL"
