"""GET /history, GET /post/{id}, GET /quota — read-only views over the cache."""
import json

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from agent import compliance_guard as guard
from db.models import Post, QueryLog
from db.session import get_db

router = APIRouter()


@router.get("/history")
async def get_history(db: Session = Depends(get_db)) -> list[dict]:
    logs = db.query(QueryLog).order_by(QueryLog.created_at.desc()).limit(50).all()
    return [
        {
            "id": log.id,
            "keyword": log.keyword,
            "filters": json.loads(log.filters or "{}"),
            "tier_used": log.tier_used,
            "result_count": log.result_count,
            "created_at": log.created_at.isoformat(),
        }
        for log in logs
    ]


@router.get("/post/{post_id}")
async def get_post(post_id: str, db: Session = Depends(get_db)) -> dict:
    post = db.get(Post, post_id)
    if post is None:
        raise HTTPException(status_code=404, detail="post not found")
    return {
        "id": post.id,
        "author": post.author,
        "headline": post.headline,
        "text": post.text,
        "posted_at": post.posted_at.isoformat() if post.posted_at else None,
        "posted_at_raw": post.posted_at_raw,
        "reactions": post.reactions,
        "url": post.url,
        "source": post.source,
        "fetched_at": post.fetched_at.isoformat(),
    }


@router.get("/quota")
async def get_quota(db: Session = Depends(get_db)) -> dict:
    return guard.get_quota(db).to_dict()
