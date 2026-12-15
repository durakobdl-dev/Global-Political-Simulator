"""Military models — per-country military power."""
from sqlalchemy import Column, String, Float, ForeignKey
from app.models.base import Base


class MilitaryPower(Base):
    """One row per country: the inputs to the strength formula.

    strength = budget_usd / 1e9 * 0.4 + personnel / 1e5 * 0.3 + tech_index * 10
    (see ``app.services.military.conflicts.strength``)
    """
    __tablename__ = "military_powers"

    id = Column(String(2), ForeignKey("countries.id"), primary_key=True)
    budget_usd = Column(Float, default=0.0)
    personnel = Column(Float, default=0.0)  # persons
    tech_index = Column(Float, default=0.0)
