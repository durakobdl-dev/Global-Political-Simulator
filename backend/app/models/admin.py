"""Admin-controlled, persistent simulation state.

``SimState`` is a singleton row (id=1) so that pause/calendar decisions
survive across the per-request sessions the API uses.
"""
from sqlalchemy import Column, Integer, Boolean, Date
from app.models.base import Base


class SimState(Base):
    __tablename__ = "sim_state"

    id = Column(Integer, primary_key=True, default=1)
    paused = Column(Boolean, default=False)
    calendar_date = Column(Date, nullable=True)


def get_sim_state(session) -> SimState:
    """Get-or-create the singleton SimState row."""
    row = session.get(SimState, 1)
    if row is None:
        row = SimState(id=1)
        session.add(row)
        session.flush()
    return row
