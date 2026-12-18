"""SQLAlchemy sync engine + session factory.

Prod: DATABASE_URL is `postgresql+psycopg://...` (psycopg 3, declared in
requirements-prod.txt) — the dialect is pinned explicitly so SQLAlchemy
never falls back to psycopg2 or a different driver. Local dev/tests:
SQLite file with no external deps.
"""
from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker
from app.core.config import settings

# Pin the PG driver dialect (psycopg 3) — matches requirements-prod.txt.
# If the URL already carries a dialect (e.g. postgresql+psycopg://), it
# wins; otherwise we append it. For SQLite the scheme is sqlite itself.
_DATABASE_URL = settings.DATABASE_URL
if _DATABASE_URL.startswith("postgresql://") or _DATABASE_URL.startswith(
    "postgres://"
):
    _DATABASE_URL = _DATABASE_URL.replace(
        "postgresql://", "postgresql+psycopg://", 1
    ).replace("postgres://", "postgresql+psycopg://", 1)

connect_args = {"check_same_thread": False} if settings.is_sqlite else {}
engine = create_engine(
    _DATABASE_URL,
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
