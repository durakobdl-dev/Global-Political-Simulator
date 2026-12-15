from sqlalchemy import Column, String, Integer, JSON
from app.models.base import Base


class EventLog(Base):
    __tablename__ = "event_log"

    id = Column(String(36), primary_key=True)  # event UUID
    day = Column(Integer, nullable=False, index=True)
    category = Column(String(40), nullable=False)
    title = Column(String(200))
    country_id = Column(String(4))
    payload = Column(JSON, default=dict)
