"""2010, 12-month simulation.

Loads the 1991 historical seed (190 countries) into an isolated in-memory
SQLite DB (never touches the dev data/gps.db file), runs 365 daily ticks
from 2010-01-01, and writes a report to the desktop:

  * TOP-5 GDP before / after
  * stability metrics (approval range, max debt/GDP, approval outliers)
  * wars and battles for the year (from the event stream)

Usage:
    venv\\Scripts\\python.exe tools\\sim_2010_12m.py [output_path]

Default output: C:\\Users\\влад\\Desktop\\simulation_2010_12m.txt
"""
import json
import sys
import time
from datetime import date, timedelta
from pathlib import Path

import sys

BACKEND = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND))

from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from sqlalchemy.pool import StaticPool  # noqa: E402

import app.models  # noqa: F401, E402  (register all tables on Base.metadata)
from app.database.db import Base  # noqa: E402
from app.models.country import Country  # noqa: E402
from app.models.diplomacy import BilateralRelation  # noqa: E402
from app.simulation.world.game_world import GameWorld  # noqa: E402

SEED_PATH = BACKEND / "data" / "historical" / "countries_1991.json"
DEFAULT_OUT = Path(r"C:\Users\влад\Desktop\simulation_2010_12m.txt")
START = date(2010, 1, 1)
TICKS = 365


def main(out_path: Path = DEFAULT_OUT) -> None:
    # Isolated in-memory DB — never touches the dev data/gps.db file.
    engine = create_engine(
        "sqlite:///file:gpssim2010?mode=memory&cache=shared&uri=True",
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

    world = GameWorld.from_session(session, start_date=START)

    countries = session.query(Country).all()
    gdp_before = {c.id: (c.gdp_usd or 0.0) for c in countries}

    events = []
    t0 = time.perf_counter()
    for i in range(TICKS):
        world.run_tick()
        events.extend(world.drain_events())
        if (i + 1) % 100 == 0:
            print(f"  tick {i + 1}/{TICKS} ({time.perf_counter() - t0:.1f}s)")
    elapsed = time.perf_counter() - t0
    print(f"{TICKS} ticks done in {elapsed:.1f}s")

    def year_of(ev) -> int:
        return (START + timedelta(days=ev.day)).year

    wars = [e for e in events
            if e.category == "politics" and "war" in (e.title or "").lower()]
    battles = [e for e in events
               if e.category == "military" and "battle" in (e.title or "").lower()]
    wars_by_year = {y: 0 for y in sorted({year_of(e) for e in wars})}
    battles_by_year = {y: 0 for y in sorted({year_of(e) for e in battles})}
    for e in wars:
        wars_by_year[year_of(e)] += 1
    for e in battles:
        battles_by_year[year_of(e)] += 1

    countries = session.query(Country).all()
    gdp_after = {c.id: (c.gdp_usd or 0.0) for c in countries}
    names = {c.id: c.name for c in countries}
    apps = [c.approval for c in countries]
    debt = [(c.public_debt_usd / c.gdp_usd) * 100
            for c in countries if c.gdp_usd]

    def top5(gdp: dict) -> list:
        return sorted(gdp.items(), key=lambda x: -x[1])[:5]

    lines: list[str] = []
    lines.append("GLOBAL POLITICAL SIMULATOR — simulation 2010, 12 months")
    lines.append(f"Seed: {SEED_PATH.name} ({len(recs)} countries)")
    lines.append(f"Period: {START} .. {START + timedelta(days=TICKS - 1)}")
    lines.append(f"{TICKS} ticks in {elapsed:.1f}s")
    lines.append("")
    lines.append("=== TOP-5 GDP BEFORE (start of 2010) ===")
    for cid, g in top5(gdp_before):
        lines.append(f"  {cid} {names.get(cid, '?'):<24} ${g:,.0f}")
    lines.append("=== TOP-5 GDP AFTER (end of 2010) ===")
    for cid, g in top5(gdp_after):
        lines.append(f"  {cid} {names.get(cid, '?'):<24} ${g:,.0f}")
    lines.append("")
    lines.append("=== STABILITY ===")
    lines.append(f"Approval range:   {min(apps):.1f} - {max(apps):.1f}")
    lines.append(f"Debt/GDP range:   {min(debt):.0f}% .. {max(debt):.0f}%  "
                 f"(negative = net surplus: seed tax rates exceed the fixed "
                 f"14% spending share; 1%/day interest compounds the offset)")
    outliers = [c for c in countries if c.approval < 20 or c.approval > 80]
    lines.append(f"Countries with approval <20 or >80: {len(outliers)}")
    notable = sorted(outliers, key=lambda c: gdp_after.get(c.id, 0),
                     reverse=True)[:10]
    if notable:
        lines.append("Most notable (top by GDP):")
        for c in notable:
            lines.append(f"  {c.id} {c.name:<24} approval={c.approval:.1f}")
    lines.append("")
    lines.append("=== WARS / BATTLES PER YEAR ===")
    years = sorted(set(wars_by_year) | set(battles_by_year))
    if years:
        for y in years:
            lines.append(f"  {y}: {wars_by_year.get(y, 0)} war declarations, "
                         f"{battles_by_year.get(y, 0)} battles")
    else:
        lines.append("  (no wars declared, no battles fought)")
    at_war = session.query(BilateralRelation).filter(
        BilateralRelation.at_war.is_(True)).all()
    lines.append(f"At-war pairs at end of simulation: {len(at_war)}")
    for rel in at_war[:15]:
        lines.append(f"  {rel.a_id} <-> {rel.b_id}")

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"\nReport written to {out_path}")
    print("\n".join(lines))


if __name__ == "__main__":
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_OUT
    main(target)
