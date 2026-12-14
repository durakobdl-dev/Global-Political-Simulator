"""SQLAlchemy sync engine + session factory.

Dev: SQLite file `data/gps.db` (stdlib driver, no external deps).
Prod Phase 18: swap DATABASE_URL to `postgresql+psycopg2://...` —
the engine factory adapts automatically via `connect_args`.
"""
from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker
from app.core.config import settings

connect_args = {"check_same_thread": False} if settings.is_sqlite else {}
engine = create_engine(
    settings.DATABASE_URL,
    pool_pre_ping=True,
    connect_args=connect_args,
)
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


def get_db():
    """Yield a SQLAlchemy session; closes it afterwards."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
