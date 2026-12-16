"""Profile 30 full-chain ticks on 190 countries; save cProfile report."""
import cProfile, pstats, io, time
from datetime import date
from pathlib import Path

sys_path_insert = __import__("sys").path
sys_path_insert.insert(0, str(Path(__file__).resolve().parents[1]))

from app.database.db import SessionLocal, Base, engine
from app.models.country import Country
from app.models.diplomacy import BilateralRelation
from app.simulation.world.game_world import GameWorld

SEED_PATH = Path(__file__).resolve().parents[1] / "data" / "historical" / "countries_1991.json"
import json

Base.metadata.create_all(bind=engine)
session = SessionLocal()
recs = json.loads(open(SEED_PATH, encoding="utf-8").read())
for cid, rec in recs.items():
    existing = session.get(Country, cid)
    if existing is None:
        session.add(Country(**rec))
    else:
        for k, v in rec.items():
            setattr(existing, k, v)
session.commit()
print(f"Loaded {len(recs)} countries")

world = GameWorld.from_session(session, start_date=date(1991, 1, 1))

prof = cProfile.Profile()
prof.enable()
t0 = time.perf_counter()
for i in range(30):
    world.run_tick()
elapsed = time.perf_counter() - t0
prof.disable()
print(f"30 profiled ticks took {elapsed:.2f}s")

s = io.StringIO()
ps = pstats.Stats(prof, stream=s).sort_stats("tottime")
ps.print_stats(30)
report = s.getvalue()
print(report)

s2 = io.StringIO()
ps2 = pstats.Stats(prof, stream=s2).sort_stats("cumtime")
ps2.print_stats(30)
cum_report = s2.getvalue()
print("\n=== TOP BY CUMTIME ===")
print(cum_report)

out = Path("C:/Users/влад/Desktop/profile_report.txt")
out.write_text(f"30 ticks on 190 countries took {elapsed:.2f}s\n\n=== TOP BY TOTTIME ===\n{report}\n=== TOP BY CUMTIME ===\n{cum_report}", encoding="utf-8")
print(f"\nReport saved to {out}")
