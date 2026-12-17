"""Military models — per-country military power and war fronts."""
from sqlalchemy import Column, String, Integer, Float, ForeignKey
from app.models.base import Base


class MilitaryPower(Base):
    """One row per country: the inputs to the strength formula.

    strength = budget_usd / 1e9 * 0.4 + personnel / 1e5 * 0.3 + tech_index * 10
    (see ``app.services.military.conflicts.strength``)
    """
    __tablename__ = "military_powers"

    id = Column(String(4), ForeignKey("countries.id"), primary_key=True)
    budget_usd = Column(Float, default=0.0)
    personnel = Column(Float, default=0.0)  # persons
    tech_index = Column(Float, default=0.0)


class Front(Base):
    """One active war line between two countries at war (military phase).

    ``progress`` is the front's position in percent: -100 = fully
    recaptured by the defender, 100 = the attacker has won the war.
    ``started_day`` is when the war began; ``last_battle_day`` is when
    the front last fought a battle; ``stall_days`` counts days without
    progress and triggers a truce (see the military engine).
    """
    __tablename__ = "fronts"

    id = Column(Integer, primary_key=True, autoincrement=True)
    att_id = Column(String(4), ForeignKey("countries.id"), index=True, nullable=False)
    def_id = Column(String(4), ForeignKey("countries.id"), index=True, nullable=False)
    progress = Column(Float, default=0.0)
    started_day = Column(Integer, default=0)
    last_battle_day = Column(Integer, default=0)
    stall_days = Column(Integer, default=0)
