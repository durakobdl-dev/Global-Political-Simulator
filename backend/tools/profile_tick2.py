"""Profile one run_tick with 190 countries to find hotspots."""
import cProfile
import pstats
import sys
from datetime import date

sys.path.insert(0, ".")

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

import app.models  # noqa: F401  (register every table on Base.metadata)
from app.database.db import Base  # noqa: E402
from app.models.country import Country  # noqa: E402
from app.services.economy.gdp import Sector  # noqa: E402
from app.simulation.world.game_world import GameWorld  # noqa: E402

engine = create_engine("sqlite://")
Base.metadata.create_all(bind=engine)
session = sessionmaker(bind=engine)()
for i in range(190):
    code = f"C{i:04d}"
    gdp = 1e11 * (1 + i * 0.05)
    c = Country(
        id=code, name=f"Country {i}",
        gdp_usd=gdp,
        population=10_000_000 * (i + 1),
        gov_budget_usd=2e10 * (i + 1),
        public_debt_usd=5e10 * (i + 1),
        inflation_pct=5.0,
        unemployment_pct=6.0,
        tax_rate_pct=25.0,
        approval=50.0,
        rd_share=0.02,
    )
    c.sectors = {
        "industry": Sector(output_base=gdp * 0.4, productivity=1.0),
        "services": Sector(output_base=gdp * 0.6, productivity=1.0),
    }
    session.add(c)
session.commit()

world = GameWorld.from_session(session, start_date=date(1991, 1, 1))

# warmup
world.run_tick()

prof = cProfile.Profile()
prof.enable()
world.run_tick()
prof.disable()

st = pstats.Stats(prof)
st.sort_stats("cumulative")
st.print_stats(40)
