"""Technology model — per-country research domains with levels."""
from sqlalchemy import Column, String, Integer, Float, ForeignKey
from app.models.base import Base


class Technology(Base):
    __tablename__ = "technologies"

    id = Column(Integer, primary_key=True, autoincrement=True)
    country_id = Column(String(4), ForeignKey("countries.id"), index=True, nullable=False)
    name = Column(String(60), nullable=False)
    level = Column(Integer, default=0)
    research_points = Column(Float, default=0.0)
