"""News model — persisted headlines generated from game events."""
from sqlalchemy import Column, String, Integer, ForeignKey
from app.models.base import Base


class NewsItem(Base):
    """One headline. ``event_type`` holds the dedupe key
    (the ``payload['type']`` of the source event); the same
    ``(category, country_id, event_type)`` is suppressed for 3 days."""
    __tablename__ = "news_items"

    id = Column(Integer, primary_key=True, autoincrement=True)
    day = Column(Integer, default=0, index=True)
    category = Column(String(40), default="", index=True)
    country_id = Column(String(2), ForeignKey("countries.id"),
                       nullable=True, index=True)
    event_type = Column(String(80), default="", index=True)
    title = Column(String(200), default="")
    body = Column(String(1000), default="")
    event_id = Column(String(40), nullable=True)
