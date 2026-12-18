"""Military tick: stall tracking, stale-truce reachability, pace.

Closed combat-phase rules:
  * a battle that sets a new |progress| record resets stall_days to 0;
    a battle without a new record (the winner flipped back, near-equal
    strengths) grows stall_days by the days since the last battle;
  * is_stale() (>= 90 game days without a new progress record) is
    checked BEFORE the next battle, so the truce path is reachable
    from the tick and a stale war ends without another battle;
  * pace: the front moves by FRONT_PROGRESS_STEP + edge per battle,
    calibrated so 100 progress accumulates in 60-150 days in the
    average scenario (one battle every WAR_RESOLUTION_COOLDOWN_DAYS).
"""
from datetime import date

import pytest

from app.models.country import Country
from app.models.diplomacy import BilateralRelation
from app.models.military import Front
from app.simulation.world.game_world import GameWorld
from app.services.military.conflicts import FRONT_PROGRESS_STEP, set_power


def _two_countries(db_session, gdp_al=2.0e12, gdp_bl=1.0e12):
    for cid, g in (("AL", gdp_al), ("BL", gdp_bl)):
        db_session.add(Country(id=cid, name=cid, gdp_usd=g,
                               population=10_000_000,
                               gov_budget_usd=0.2 * g))
    db_session.commit()


def _declare_war(db_session, world, day, score=-50.0):
    """Seed the at-war state exactly as the diplomacy tick would."""
    db_session.add(BilateralRelation(a_id="AL", b_id="BL", at_war=True,
                                    score=float(score), baseline=float(score)))
    db_session.commit()


def test_military_tick_front_progress_step(db_session, world):
    """A decisive battle moves the front by FRONT_PROGRESS_STEP + edge.

    500 vs 50 power budget -> edge clamps to 1, so the step is
    FRONT_PROGRESS_STEP + 1.0 exactly. The first battle lands on day 7
    (7-day cooldown after the day-1 declaration) and sets a progress
    record, so stall stays 0.
    """
    _two_countries(db_session)
    world = GameWorld.from_session(db_session, start_date=date(1991, 1, 1))
    world.run_tick()  # day 1
    _declare_war(db_session, world, day=world.time.day_index)
    set_power(world, "AL", 500)  # strength 200
    set_power(world, "BL", 50)   # strength 20 -> edge clamps to 1
    db_session.commit()

    for _ in range(6):
        world.run_tick()  # days 2..7: first battle on day 7

    front = db_session.query(Front).one()
    assert front.progress == pytest.approx(FRONT_PROGRESS_STEP + 1.0)
    assert front.stall_days == 0, "a progress record resets the stall counter"


def test_military_tick_stale_truce_ends_war(db_session, world):
    """A stale front is reachable from the tick: it ends as a truce
    before the next battle; the front is deleted, at_war cleaned,
    score normalized to 0, baseline re-anchored to 0."""
    _two_countries(db_session)
    world = GameWorld.from_session(db_session, start_date=date(1991, 1, 1))
    world.run_tick()  # day 1
    _declare_war(db_session, world, day=world.time.day_index)
    front = Front(att_id="AL", def_id="BL", started_day=1,
                  last_battle_day=1, stall_days=Front.STALE_DAYS,
                  progress=50.0)
    db_session.add(front)
    db_session.commit()

    world.run_tick()  # day 2: the stale check must fire before any battle

    assert db_session.query(Front).count() == 0, "truce deletes the front"
    rel = db_session.query(BilateralRelation).one()
    assert rel.at_war is False
    assert rel.score == 0, "truce normalizes the score to 0"
    assert rel.baseline == 0.0, "truce re-anchors the drift baseline to 0"

    evs = [e for e in world.drain_events()
           if e.category == "military" and "war ended" in (e.title or "").lower()]
    assert len(evs) == 1
    assert evs[0].payload.get("reason") == "truce"


def test_military_tick_no_progress_grows_stall(db_session, world):
    """Near-equal strengths: edge 0, jitter decides each battle. A
    battle without a new |progress| record must grow stall_days by
    the days since the last battle (7-day cooldown), not reset it."""
    _two_countries(db_session)
    world = GameWorld.from_session(db_session, start_date=date(1991, 1, 1))
    world.run_tick()  # day 1
    _declare_war(db_session, world, day=world.time.day_index)
    set_power(world, "AL", 100)  # strength 40
    set_power(world, "BL", 100)  # strength 40 -> edge 0, jitter decides
    db_session.commit()

    for _ in range(13):
        world.run_tick()  # days 2..14: battles on day 7 and day 14

    front = db_session.query(Front).one()
    # After two 40-vs-40 battles (edge 0): the second battle either set
    # a new |progress| record (stall 0) or flipped back (stall += 7).
    assert front.stall_days in (0, 7), \
        f"stall must be 0 (record) or 7 (no record, one cooldown), " \
        f"got {front.stall_days}"


def test_end_war_reanchors_baseline(db_session, world):
    """After any war ending the drift baseline is re-anchored to 0, so
    mean reversion does not drag the pair back through the war
    threshold (no endless re-war flow)."""
    _two_countries(db_session)
    db_session.add(BilateralRelation(a_id="AL", b_id="BL", at_war=True,
                                    score=-80.0, baseline=-80.0))
    set_power(world, "AL", 500)
    set_power(world, "BL", 50)
    db_session.commit()

    from app.services.military.conflicts import end_war
    end_war(world, "AL", "BL", "att", "occupation", day=7)

    rel = db_session.query(BilateralRelation).one()
    assert rel.at_war is False
    assert rel.baseline == 0.0, "post-war drift must be anchored at peace"


def test_front_progress_step_calibration():
    """Calibration gate: 100 progress in 60-150 days at the 7-day
    cooldown (the average-scenario pace the combat phase was tuned for)."""
    from app.simulation.world.game_world import WAR_RESOLUTION_COOLDOWN_DAYS
    battles_for_100 = int(100.0 / FRONT_PROGRESS_STEP)
    days_for_100 = battles_for_100 * WAR_RESOLUTION_COOLDOWN_DAYS
    assert 60 <= days_for_100 <= 150, (
        f"average-scenario pace off-corridor: {battles_for_100} battles "
        f"x {WAR_RESOLUTION_COOLDOWN_DAYS}d = {days_for_100}d")
