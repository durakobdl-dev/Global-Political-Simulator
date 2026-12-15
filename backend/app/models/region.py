from sqlalchemy import Column, String, ForeignKey, Integer, Float
from app.models.base import Base


class Region(Base):
    __tablename__ = "regions"
    __table_args__ = (
        {"mysql_charset": "utf8mb4"},  # harmless for SQLite, useful on PG later
    )

    id = Column(String(24), primary_key=True)  # "{country_id}:{i}"
    country_id = Column(String(4), ForeignKey("countries.id"), nullable=False, index=True)
    name = Column(String(80))
    weight = Column(Float, default=0.0)  # fractions must sum to 1.0 per country
    population = Column(Integer, default=0)
    gdp_usd = Column(Float, default=0.0)
    development_index = Column(Float, default=50.0)
    unrest = Column(Float, default=10.0)
