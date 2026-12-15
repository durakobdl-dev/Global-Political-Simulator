"""Energy profile — one row per country."""
from sqlalchemy import Column, String, Float, JSON
from app.models.base import Base


class EnergyProfile(Base):
    __tablename__ = "energy_profiles"

    country_id = Column(String(4), primary_key=True)  # ISO 3166-1 alpha-2, widened from 2
    # Generation mix shares summing to 1.0, e.g. {"coal": 0.4, "gas": 0.3, ...}
    mix = Column(JSON, default=dict)
    capacity_tw = Column(Float, default=0.0)   # GW of generation capacity
    demand_tw = Column(Float, default=0.0)     # GW of peak demand
    price_index = Column(Float, default=1.0)   # 1.0 = baseline
