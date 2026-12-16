"""Debug script to check if sanctions multiplier is applied."""
import sys
sys.path.insert(0, '/c/code/GLOBAL POLITICAL SIMULATOR/backend')

from app.models.country import Country
from app.models.diplomacy import BilateralRelation
from app.services.diplomacy.relations import impose_sanctions, trade_flags
from app.services.economy.trade import apply_trade

# Create test session dynamically
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.database.db import Base

name = "gpstest-debug"
engine = create_engine(
    f"sqlite:///file:{name}?mode=memory&cache=shared&uri=True",
    connect_args={"check_same_thread": False},
)
Base.metadata.create_all(bind=engine)
session = sessionmaker(bind=engine)()

# Add countries
a = Country(id="US", name="USA", gdp_usd=6.4e12)
b = Country(id="RU", name="Russia", gdp_usd=1.0e12)
session.add(a)
session.add(b)
session.flush()

# Check trade_flags before sanctions
tariff, sanctioned = trade_flags(session, "US", "RU")
print(f"Before sanctions: tariff={tariff}, sanctioned={sanctioned}")

# Impose sanctions
r = impose_sanctions(session, "US", "RU")
print(f"After sanctions: sanctions={r.sanctions}, score={r.score}")

# Check trade_flags after sanctions
tariff2, sanctioned2 = trade_flags(session, "US", "RU")
print(f"After sanctions: tariff={tariff2}, sanctioned={sanctioned2}")

# Apply trade
apply_trade(a, [b])
base = a.trade_balance
print(f"Base trade balance: {base}")

# Apply trade again
apply_trade(a, [b])
delta = a.trade_balance - base
print(f"Delta: {delta}")
print(f"Expected (base * 0.2): {base * 0.2}")
print(f"Reduction: {(1 - delta/base) * 100}")

session.close()
