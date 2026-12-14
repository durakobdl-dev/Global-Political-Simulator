"""Single declarative Base — re-exported from the db layer so
models and engine always share one metadata."""
from app.database.db import Base  # noqa: F401
