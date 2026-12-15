"""News API — read access to generated headlines."""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database.db import get_db
from app.models.news import NewsItem

router = APIRouter(prefix="/api/news", tags=["news"])


@router.get("/latest")
def latest(limit: int = 50, db: Session = Depends(get_db)):
    limit = max(1, min(int(limit), 200))
    items = (db.query(NewsItem)
             .order_by(NewsItem.day.desc(), NewsItem.id.desc())
             .limit(limit).all())
    return [
        {"id": i.id, "day": i.day, "category": i.category,
         "country_id": i.country_id, "event_type": i.event_type,
         "title": i.title, "body": i.body, "event_id": i.event_id}
        for i in items
    ]
