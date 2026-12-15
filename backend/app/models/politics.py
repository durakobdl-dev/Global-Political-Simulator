"""Politics models — parties, elections, governments."""
from sqlalchemy import Column, String, Integer, Float, Boolean, JSON, ForeignKey
from app.models.base import Base


class Party(Base):
    __tablename__ = "parties"

    id = Column(Integer, primary_key=True, autoincrement=True)
    country_id = Column(String(4), ForeignKey("countries.id"), index=True, nullable=False)
    name = Column(String(120), nullable=False)
    ideology = Column(String(40), default="centrist")
    support = Column(Float, default=0.0)       # vote share 0..1
    popularity = Column(Float, default=50.0)   # leader popularity 0..100


class Election(Base):
    __tablename__ = "elections"

    id = Column(Integer, primary_key=True, autoincrement=True)
    country_id = Column(String(4), ForeignKey("countries.id"), index=True, nullable=False)
    day = Column(Integer, nullable=False, index=True)
    results = Column(JSON, default=dict)       # party name -> vote share
    winner_party_id = Column(Integer, ForeignKey("parties.id"))


class Government(Base):
    __tablename__ = "governments"

    id = Column(Integer, primary_key=True, autoincrement=True)
    country_id = Column(String(4), ForeignKey("countries.id"), index=True, nullable=False)
    type = Column(String(40), default="parliamentary")
    head_party_id = Column(Integer, ForeignKey("parties.id"), nullable=False)
    coalition_party_ids = Column(JSON, default=list)
    formed_day = Column(Integer, default=0, index=True)
    resigned = Column(Boolean, default=False)
