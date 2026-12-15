"""Infrastructure profile — one row per country."""
from sqlalchemy import Column, String, Float
from app.models.base import Base


class Infrastructure(Base):
    __tablename__ = "infrastructure_profiles"

    country_id = Column(String(4), primary_key=True)  # ISO 3166-1 alpha-2, widened from 2
    logistics = Column(Float, default=0.0)
    hospitals = Column(Float, default=0.0)
    schools = Column(Float, default=0.0)
    grid = Column(Float, default=0.0)
