"""Diplomacy models — bilateral relations and alliances."""
from sqlalchemy import (
    Column, String, Integer, Float, Boolean, JSON, UniqueConstraint, ForeignKey,
)
from app.models.base import Base


class BilateralRelation(Base):
    """Pairwise state for two countries.

    Canonical ordering: ``a_id < b_id`` (one row per unordered pair,
    enforced by a unique constraint). Score ranges [-100, 100];
    ``baseline`` is the mean-reversion target for ``drift``.
    ``power_ratio`` stores b_id/a_id, so the smaller country sees a
    ratio > 1 when it is stronger.
    """
    __tablename__ = "bilateral_relations"
    __table_args__ = (UniqueConstraint("a_id", "b_id"),)

    id = Column(Integer, primary_key=True, autoincrement=True)
    a_id = Column(String(4), ForeignKey("countries.id"), index=True, nullable=False)
    b_id = Column(String(4), ForeignKey("countries.id"), index=True, nullable=False)
    score = Column(Float, default=0.0)
    baseline = Column(Float, default=0.0)
    at_war = Column(Boolean, default=False)
    allies = Column(Boolean, default=False)
    trade_agreement = Column(Boolean, default=False)
    sanctions = Column(Boolean, default=False)
    power_ratio = Column(Float, default=1.0)
    # Last day a battle was resolved for this pair (military tick guard).
    resolved_day = Column(Integer, default=0, nullable=False)


class Alliance(Base):
    """Multilateral defense pact: 3+ countries, pair scores >= 60."""
    __tablename__ = "alliances"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(120), default="")
    country_ids = Column(JSON, default=list)
    formed_day = Column(Integer, default=0, index=True)
