from sqlalchemy import Column, String, Integer, Float, Boolean, JSON
from app.models.base import Base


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

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        # Plain in-memory attributes (not columns; reset per load).
        self.sectors: dict = {}
        self.trade_balance: float = 0.0
        self.trade_revenue: float = 0.0
