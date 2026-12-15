"""Ecology profile — one row per country."""
from sqlalchemy import Column, String, Float, JSON
from app.models.base import Base


class Ecology(Base):
    __tablename__ = "ecology_profiles"

    country_id = Column(String(4), primary_key=True)  # ISO 3166-1 alpha-2, widened from 2
    pollution = Column(Float, default=0.0)
    climate_vulnerability = Column(Float, default=0.5)
    disaster_risk = Column(Float, default=0.1)
    mix = Column(JSON, default=dict)
