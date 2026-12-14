from sqlalchemy import Column, String, Integer, JSON, Date
from app.models.base import Base


class WorldSnapshot(Base):
    """Autosave: one row per tick day (JSON of core state)."""
    __tablename__ = "world_snapshots"

    day = Column(Integer, primary_key=True)
    date = Column(Date, nullable=False)
    payload = Column(JSON, default=dict)
