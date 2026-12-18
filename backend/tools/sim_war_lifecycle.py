"""War lifecycle simulation — 12 months with detailed front tracking.

Tracks: war start/end, duration, outcomes (occupation/capitulation/truce),
reparations, diplomacy score changes, front progress per battle.
"""
import json
import sys
import time
from datetime import date, timedelta
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND))

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import app.models  # noqa: F401
from app.database.db import Base
from app.models.country import Country
from app.models.diplomacy import BilateralRelation
from app.simulation.world.game_world import GameWorld
from app.services.military.conflicts import REPARATIONS_FRACTION, DIPLOMACY_SCORE_SHIFT

SEED_PATH = BACKEND / "data" / "historical" / "countries_1991.json"
DEFAULT_OUT = Path(r"C:\Users\влад\Desktop\simulation_war_lifecycle.txt")
START = date(2010, 1, 1)
TICKS = 365


def main(out_path: Path = DEFAULT_OUT) -> None:
    engine = create_engine(
        "sqlite:///file:gpssim_warlc?mode=memory&cache=shared&uri=True",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    session = sessionmaker(bind=engine, expire_on_commit=False)()

    recs = json.loads(SEED_PATH.read_text(encoding="utf-8"))
    for rec in recs.values():
        session.add(Country(**rec))
    session.commit()
    print(f"Loaded {len(recs)} countries from {SEED_PATH.name}")

    # Seed the deterministic relation subset so the combat phase has
    # wars to show (see app/services/diplomacy/relation_seed.py).
    from app.services.diplomacy.relation_seed import seed_relations
    gdp = {cid: (c["gdp_usd"] or 0.0) for cid, c in recs.items()}
    n_rels = seed_relations(session, gdp)
    session.commit()
    print(f"Seeded {n_rels} bilateral relations (deterministic subset)")

    world = GameWorld.from_session(session, start_date=START)

    countries = session.query(Country).all()
    gdp_before = {c.id: (c.gdp_usd or 0.0) for c in countries}
    names = {c.id: c.name for c in countries}

    events = []
    t0 = time.perf_counter()
    for i in range(TICKS):
        world.run_tick()
        events.extend(world.drain_events())
        if (i + 1) % 50 == 0:
            print(f"  tick {i + 1}/{TICKS} ({time.perf_counter() - t0:.1f}s)")
    elapsed = time.perf_counter() - t0
    print(f"{TICKS} ticks done in {elapsed:.1f}s")

    # --- Parse military events for war lifecycle ---
    from app.models.military import Front

    declarations = {}  # (att, target) -> first declaration day
    for ev in events:
        if ev.category != "politics":
            continue
        payload = ev.payload or {}
        if payload.get("type") != "war":
            continue
        a, t = payload.get("country_id"), payload.get("target_id")
        if not a or not t:
            continue
        pair = (a, t) if a < t else (t, a)
        if pair not in declarations:
            declarations[pair] = ev.day

    battles = {}      # (att, def) canonical -> [battle days]
    war_ends = {}     # (att, def) canonical -> [end days]
    for ev in events:
        if ev.category != "military":
            continue
        payload = ev.payload or {}
        ptype = payload.get("type")
        if ptype == "battle":
            a, d = payload.get("attacker_id"), payload.get("defender_id")
            key = (a, d) if a < d else (d, a)
            battles.setdefault(key, []).append(ev.day)
        elif ptype == "war_end":
            a, d = payload.get("attacker_id"), payload.get("defender_id")
            key = (a, d) if a < d else (d, a)
            war_ends.setdefault(key, []).append(ev.day)

    # Per-war summary: start (declaration) -> end, duration, outcome, GDP
    war_pairs = sorted(set(declarations) | set(war_ends))
    ended_wars = []
    ongoing_wars = []
    for pair in war_pairs:
        att, def_ = pair
        start_day = declarations.get(pair)
        ends = war_ends.get(pair, [])
        final_reason = None
        winner_id = None
        if ends:
            last_end = [e for e in events if e.payload and e.payload.get("type") == "war_end"
                        and (e.payload.get("attacker_id"), e.payload.get("defender_id")) in
                        ((att, def_), (def_, att))][-1]
            final_reason = last_end.payload.get("reason", "unknown")
            winner_id = last_end.payload.get("winner_id")
            end_day = ends[-1]
        else:
            end_day = None

        # Get GDP before/after for both countries
        att_country = session.get(Country, att)
        def_country = session.get(Country, def_)

        entry = {
            "attacker": att,
            "defender": def_,
            "start_day": start_day,
            "end_day": end_day,
            "duration_days": (end_day - start_day) if (start_day is not None and end_day is not None) else None,
            "final_reason": final_reason,
            "winner_id": winner_id,
            "battle_count": len(battles.get(pair, [])),
            "att_gdp_before": gdp_before.get(att),
            "def_gdp_before": gdp_before.get(def_),
            "att_gdp_after": att_country.gdp_usd if att_country else None,
            "def_gdp_after": def_country.gdp_usd if def_country else None,
        }
        (ended_wars if end_day is not None else ongoing_wars).append(entry)

    # --- Calculate stats ---
    total_wars = len(ended_wars) + len(ongoing_wars)
    avg_duration = None
    if ended_wars:
        durs = [w["duration_days"] for w in ended_wars if w["duration_days"] is not None]
        avg_duration = sum(durs) / len(durs) if durs else None

    # Duration distribution
    short_wars = [w for w in ended_wars if w["duration_days"] and w["duration_days"] <= 60]
    medium_wars = [w for w in ended_wars if w["duration_days"] and 60 < w["duration_days"] <= 150]
    long_wars = [w for w in ended_wars if w["duration_days"] and w["duration_days"] > 150]

    def _gdp_delta(cid, before, after):
        if before and after is not None:
            return ((after - before) / before) * 100.0
        return None

    print(f"\n=== WAR LIFECYCLE REPORT ===")
    print(f"Total wars (ended + ongoing): {total_wars}")
    if ended_wars:
        print(f"Ended wars: {len(ended_wars)}")
        print(f"  Average duration: {avg_duration:.1f} days")
        print(f"  In 2-5 month corridor (60-150d): {len(medium_wars)}")
        print(f"  Fast (<60d): {len(short_wars)}, slow (>150d): {len(long_wars)}")
    if ongoing_wars:
        print(f"Ongoing wars at end: {len(ongoing_wars)}")
        for ow in ongoing_wars[:5]:
            print(f"  {ow['attacker']} vs {ow['defender']}: started day {ow['start_day']}, "
                  f"{ow['battle_count']} battles, still at war")

    # Outcome breakdown
    if ended_wars:
        from collections import Counter
        outcome_counts = Counter(w["final_reason"] for w in ended_wars)
        print(f"\nOutcomes: {dict(outcome_counts)}")

    # At-war count at end
    at_war_rels = session.query(BilateralRelation).filter(
        BilateralRelation.at_war.is_(True)).all()
    print(f"\nAt-war pairs at end: {len(at_war_rels)}")
    for rel in at_war_rels[:10]:
        print(f"  {rel.a_id} <-> {rel.b_id} (score={rel.score:.1f})")

    # Per-war detail: declaration -> end, outcome, reparations, score, GDP
    print(f"\n=== PER-WAR REPORT ===")
    for w in ended_wars:
        att, def_ = w["attacker"], w["defender"]
        # winner_id is the "att"/"def" flag: map to the two country ids
        win_flag = w["winner_id"]
        winner_id = att if win_flag == "att" else def_
        loser_id  = def_ if win_flag == "att" else att
        def _delta(cid):
            b = w["att_gdp_before"] if cid == att else w["def_gdp_before"]
            a = w["att_gdp_after"]  if cid == att else w["def_gdp_after"]
            return _gdp_delta(cid, b, a)
        win_d = _delta(winner_id)
        lose_d = _delta(loser_id)
        rel = session.query(BilateralRelation).filter(
            BilateralRelation.a_id == att, BilateralRelation.b_id == def_).one_or_none()
        score = rel.score if rel else None
        corridor = "OK" if (w["duration_days"] or 0) <= 150 else "OUT"
        print(f"  {att} vs {def_}: day {w['start_day']} -> day {w['end_day']} "
              f"({w['duration_days']}d, {corridor}), {w['final_reason']}, "
              f"{w['battle_count']} battles, winner {winner_id}")
        if win_d is not None and lose_d is not None:
            print(f"    GDP: winner {winner_id} {win_d:+.1f}%, loser {loser_id} {lose_d:+.1f}% "
                  f"(reparations = 3% of loser GDP unless truce); "
                  f"post-war score {score:+.1f}")

    # GDP change summary
    print(f"\n=== GDP CHANGES (war countries) ===")
    # Simple: show countries involved in wars
    war_countries = set()
    for w in ended_wars + ongoing_wars:
        war_countries.add(w["attacker"])
        war_countries.add(w["defender"])

    for cid in sorted(war_countries)[:20]:
        c = session.get(Country, cid)
        if c:
            gdp_pct_change = ((c.gdp_usd or 0) - gdp_before.get(cid, 0)) / max(gdp_before.get(cid, 1), 1) * 100
            print(f"  {cid} {names.get(cid, '?')}: GDP ${gdp_before.get(cid, 0):,.0f} -> ${c.gdp_usd:,.0f} ({gdp_pct_change:+.1f}%)")

    # Write report
    lines: list[str] = []
    lines.append("GLOBAL POLITICAL SIMULATOR — war lifecycle simulation, 12 months")
    lines.append(f"Seed: {SEED_PATH.name} ({len(recs)} countries)")
    lines.append(f"Period: {START} .. {START + timedelta(days=TICKS - 1)}")
    lines.append(f"{TICKS} ticks in {elapsed:.1f}s")
    lines.append("")
    lines.append("=== WAR LIFECYCLE ===")
    lines.append(f"Total wars: {total_wars}")
    if ended_wars:
        lines.append(f"Ended wars: {len(ended_wars)}")
        if avg_duration is not None:
            lines.append(f"  Average duration: {avg_duration:.1f} days")
        lines.append(f"  Duration corridor 2-5 months (60-150d): "
                     f"in={len(medium_wars)}, fast<60={len(short_wars)}, slow>150={len(long_wars)}")
        from collections import Counter
        outcome_counts = Counter(w["final_reason"] for w in ended_wars)
        lines.append(f"  Outcomes: {dict(outcome_counts)}")
    if ongoing_wars:
        lines.append(f"Ongoing wars at end: {len(ongoing_wars)}")
    lines.append("")
    lines.append("=== PER-WAR REPORT ===")
    if ended_wars:
        for w in ended_wars:
            att, def_ = w["attacker"], w["defender"]
            corridor = "IN 2-5mo" if (w["duration_days"] or 0) <= 150 else "OUT >5mo"
            winner = w["winner_id"]
            lines.append(
                f"  {att} vs {def_}: start day {w['start_day']} -> end day {w['end_day']} "
                f"({w['duration_days']}d {corridor}), outcome={w['final_reason']}, "
                f"winner={winner}, {w['battle_count']} battles")
            lines.append(
                f"    GDP {att}: ${w['att_gdp_before']:,.0f} -> ${w['att_gdp_after']:,.0f}; "
                f"GDP {def_}: ${w['def_gdp_before']:,.0f} -> ${w['def_gdp_after']:,.0f}"
                f" (reparations = 3% of loser GDP unless truce)")
            rel = session.query(BilateralRelation).filter(
                BilateralRelation.a_id == att,
                BilateralRelation.b_id == def_).one_or_none()
            if rel is not None:
                lines.append(f"    Post-war diplomacy: score={rel.score:+.1f}, "
                             f"baseline={rel.baseline:+.1f} (re-anchored to 0 = no re-war)")
    elif ongoing_wars:
        lines.append("  (no ended wars this run)")
    lines.append("")
    lines.append("=== BATTLES PER PAIR ===")
    if battles:
        for key, days in sorted(battles.items()):
            lines.append(f"  {key[0]} vs {key[1]}: {len(days)} battles "
                         f"(days {min(days)}..{max(days)})")
    else:
        lines.append("  No battles this run")
    lines.append("")
    lines.append("=== DIPLOMACY SCORES AT END ===")
    all_rels = session.query(BilateralRelation).all()
    for rel in all_rels:
        status = "AT_WAR" if rel.at_war else f"peace(score={rel.score:+.1f})"
        lines.append(f"  {rel.a_id} <-> {rel.b_id}: {status}")
    lines.append("")
    lines.append("=== GDP BEFORE (top 10) ===")
    for cid, g in sorted(gdp_before.items(), key=lambda x: -x[1])[:10]:
        lines.append(f"  {cid} {names.get(cid, '?'):<24} ${g:,.0f}")
    lines.append("")
    lines.append("=== GDP AFTER (all) ===")
    countries_after = session.query(Country).all()
    for c in countries_after:
        gdp_after = c.gdp_usd or 0.0
        gdp_before_c = gdp_before.get(c.id, 0.0)
        pct = (gdp_after - gdp_before_c) / max(gdp_before_c, 1) * 100
        lines.append(f"  {c.id} {names.get(c.id, '?'):<24} ${gdp_after:,.0f} ({pct:+.1f}%)")

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"\nReport written to {out_path}")
    print("\n".join(lines))


if __name__ == "__main__":
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_OUT
    main(target)