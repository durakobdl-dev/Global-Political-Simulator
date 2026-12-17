"""All models import here so Base.metadata sees every table
(for create_all and Alembic autogenerate)."""
from app.models.base import Base  # noqa: F401
from app.models.country import Country
from app.models.region import Region
from app.models.event import EventLog
from app.models.snapshot import WorldSnapshot
from app.models.technology import Technology
from app.models.energy import EnergyProfile
from app.models.ecology import Ecology
from app.models.infrastructure import Infrastructure
from app.models.politics import Party, Election, Government
from app.models.diplomacy import BilateralRelation, Alliance
from app.models.military import MilitaryPower, Front
from app.models.news import NewsItem
from app.models.admin import SimState

__all__ = [
    "Base", "Country", "Region", "EventLog", "WorldSnapshot", "Technology",
    "EnergyProfile", "Ecology", "Infrastructure",
    "Party", "Election", "Government",
    "BilateralRelation", "Alliance",
    "MilitaryPower", "Front",
    "NewsItem",
    "SimState",
]
