"""Cache-first read/write helpers over the posts table."""
from datetime import datetime, timedelta

from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from db.models import Post

_CUTOFFS: dict[str, timedelta] = {
    "past-24h": timedelta(days=1),
    "past-week": timedelta(weeks=1),
    "past-month": timedelta(days=30),
}


def get_cached_posts(
    db: Session, keyword: str, date_posted: str = "any", limit: int = 20
) -> list[Post]:
    pattern = f"%{keyword}%"
    recency = func.coalesce(Post.posted_at, Post.fetched_at)
    query = db.query(Post).filter(
        or_(Post.keyword.ilike(pattern), Post.text.ilike(pattern))
    )
    if date_posted in _CUTOFFS:
        query = query.filter(recency >= datetime.utcnow() - _CUTOFFS[date_posted])
    return query.order_by(recency.desc()).limit(limit).all()


def get_posts_by_ids(db: Session, ids: list[str]) -> list[Post]:
    if not ids:
        return []
    return db.query(Post).filter(Post.id.in_(ids)).all()


def upsert_posts(db: Session, items: list[dict], keyword: str) -> list[Post]:
    """Insert genuinely new posts; refresh mutable fields on known ones.

    Returns only the NEW rows — callers use this delta for quota accounting
    and vector indexing, so cached posts are never double-counted.
    """
    new_rows: list[Post] = []
    for item in items:
        existing = db.get(Post, item["id"])
        if existing is not None:
            existing.reactions = max(existing.reactions, item.get("reactions", 0))
            if item.get("text"):
                existing.text = item["text"]
            continue
        row = Post(keyword=keyword, **item)
        db.add(row)
        new_rows.append(row)
    db.commit()
    return new_rows
