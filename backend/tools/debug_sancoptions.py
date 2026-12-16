"""Debug: replicate the test flow with rel_map and check sanctions propagation."""
import sys
sys.path.insert(0, '/c/code/GLOBAL POLITICAL SIMULATOR/backend')

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
import uuid

from app.database.db import Base
from app.models.country import Country
from app.models.diplomacy import BilateralRelation
from app.services.diplomacy.relations import impose_sanctions, trade_flags
from app.services.economy.trade import apply_trade, trade_flags_from_map

name = f"gpstest-{uuid.uuid4().hex[:8]}"
engine = create_engine(
    f"sqlite:///file:{name}?mode=memory&cache=shared&uri=True",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
Base.metadata.create_all(bind=engine)
session = sessionmaker(bind=engine)()

# Add countries
a = Country(id="US", name="USA", gdp_usd=6.4e12)
b = Country(id="RU", name="Russia", gdp_usd=1.0e12)
session.add(a)
session.add(b)
session.flush()

# Build rel_map BEFORE sanctions
all_rels = session.query(BilateralRelation).all()
rel_map = {(r.a_id, r.b_id) if r.a_id < r.b_id else (r.b_id, r.a_id): r
           for r in all_rels}
print(f"rel_map keys: {list(rel_map.keys())}")
print(f"rel_map objects: {[r for r in rel_map.values()]}")

# apply_trade WITHOUT sanctions
apply_trade(a, [b], rel_map=rel_map)
base = a.trade_balance
print(f"\nBase (no sanctions): {base}")

# Impose sanctions
r = impose_sanctions(session, "US", "RU")
print(f"Relation object in rel_map: {rel_map.get(('RU', 'US'))}")
print(f"sanctions flag: {rel_map.get(('RU', 'US')).sanctions}")
print(f"Is same object? {rel_map.get(('RU', 'US')) is r}")

# Check trade_flags_from_map directly
eff_tariff, sanctioned = trade_flags_from_map(rel_map, "US", "RU")
print(f"trade_flags_from_map: tariff={eff_tariff}, sanctioned={sanctioned}")

# apply_trade WITH sanctions
apply_trade(a, [b], rel_map=rel_map)
delta = a.trade_balance - base
print(f"\nDelta (with sanctions): {delta}")
print(f"Expected 80% of base: {base * 0.8}")
print(f"Is delta < 0.25 * base? {delta < base * 0.25}")
