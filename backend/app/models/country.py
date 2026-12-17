from sqlalchemy import Column, String, Integer, Float, Boolean, JSON
from sqlalchemy.types import TypeDecorator
from app.models.base import Base


class SectorJSON(TypeDecorator):
    """Stores {name: {output_base, productivity}} in a JSON column.

    In Python, ``Country.sectors`` holds ``Sector`` dataclass objects.
    The decorator transparently converts to/from plain dict on flush/load
    so the ORM never tries to JSON-serialize a ``Sector`` instance.
    """

    impl = JSON
    cache_ok = True

    def process_bind_param(self, value, dialect):
        """Python -> DB: convert Sector dataclass to plain dict."""
        from app.services.economy.gdp import Sector
        if value is None:
            return value
        return {
            name: (s if isinstance(s, dict) else
                   {"output_base": s.output_base, "productivity": s.productivity})
            for name, s in value.items()
        }

    def process_result_value(self, value, dialect):
        """DB -> Python: convert plain dict back to Sector dataclass."""
        from app.services.economy.gdp import Sector
        if value is None:
            return {}
        return {
            name: Sector(output_base=s["output_base"],
                         productivity=s.get("productivity", 1.0))
            for name, s in value.items()
        }


class Country(Base):
    __tablename__ = "countries"

    id = Column(String(4), primary_key=True)  # ISO 3166-1 alpha-2, widened from 2
    name = Column(String(120), nullable=False)
    iso_a3 = Column(String(3))
    population = Column(Integer, default=0)
    gdp_usd = Column(Float, default=0.0)
    gdp_per_capita_usd = Column(Float, default=0.0)
    gov_budget_usd = Column(Float, default=0.0)
    public_debt_usd = Column(Float, default=0.0)
    reserves_usd = Column(Float, default=0.0)  # surplus above debt paydown (Вариант А)
    inflation_pct = Column(Float, default=0.0)
    unemployment_pct = Column(Float, default=0.0)
    political_system = Column(String(40))
    currency_code = Column(String(3))
    capital = Column(String(120))
    food_index = Column(Float, default=50.0)
    health_index = Column(Float, default=50.0)
    education_index = Column(Float, default=50.0)
    corruption_index = Column(Float, default=50.0)
    approval = Column(Float, default=50.0)  # government approval 0-100
    tax_rate_pct = Column(Float, default=25.0)
    rd_share = Column(Float, default=0.02)  # fraction of budget to R&D
    data_source = Column(JSON, default=dict)  # per-field source strings
    confidence_level = Column(Float, default=1.0)
    is_player = Column(Boolean, default=False)
    sectors = Column(SectorJSON, nullable=False, default=dict)

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        # Plain in-memory attributes (not columns; reset per load).
        self.trade_balance: float = 0.0
        self.trade_revenue: float = 0.0
        # Normalize sectors to Sector instances. They may arrive as plain
        # dicts from a JSON seed / autosave payload (Country(**rec)); the
        # DB-load path (SectorJSON.process_result_value) already yields
        # Sector objects, and this keeps every construction path consistent.
        raw = self.sectors
        if raw:
            from app.services.economy.gdp import sectors_from_payload
            self.sectors = sectors_from_payload(raw)
