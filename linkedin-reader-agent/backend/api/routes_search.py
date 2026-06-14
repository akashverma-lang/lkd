"""POST /search and GET /search/stream — the full request lifecycle.

Pipeline (shared by both endpoints):
  quota check -> LLM query parse -> cache (Postgres + Chroma semantic)
  -> Tier 1 public web search -> Tier 2 logged-in browser (only if needed)
  -> persist + embed -> LLM rank/digest -> result.
"""
import json
import logging
from collections.abc import AsyncGenerator
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from agent import (
    browser_fetcher,
    extractor,
    public_search,
    query_parser,
    summarizer,
    url_builder,
)
from agent import compliance_guard as guard
from agent.compliance_guard import NotLoggedInError, QuotaExceededError
from config import get_settings
from db import cache, vector
from db.models import Post, QueryLog
from db.session import SessionLocal, get_db

logger = logging.getLogger(__name__)
router = APIRouter()

DatePosted = Literal["past-24h", "past-week", "past-month", "any"]


class SearchFilters(BaseModel):
    date_posted: DatePosted = "any"
    sort_by: Literal["date", "relevance"] = "date"
    content_type: Literal["any", "posts", "articles", "videos"] = "any"
    max_posts: int = Field(default=20, ge=1, le=100)
    from_scope: Literal["anyone", "following", "first"] = "anyone"


class SearchRequest(BaseModel):
    keyword: str = Field(min_length=1, max_length=256)
    filters: SearchFilters = SearchFilters()
    model: str = ""


def _serialize(post: Post) -> dict:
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
    }


async def _pipeline(
    req: SearchRequest, db: Session
) -> AsyncGenerator[tuple[str, dict], None]:
    settings = get_settings()
    f = req.filters

    # Step 2: rate limit first — fail fast with a friendly message.
    quota = guard.get_quota(db)
    if quota.searches_remaining <= 0:
        raise QuotaExceededError(
            f"Daily search cap reached ({quota.search_cap}/day). It resets at midnight."
        )

    # Step 3: LLM query normalization.
    yield "progress", {"stage": "parsing query"}
    parsed = await query_parser.parse_query(req.keyword, req.model)
    keyword = parsed["keyword"]

    # Step 4: cache-first — structured hits from Postgres + semantic hits from Chroma.
    yield "progress", {"stage": "checking cache"}
    found: dict[str, Post] = {
        p.id: p for p in cache.get_cached_posts(db, keyword, f.date_posted, f.max_posts)
    }
    semantic_ids = [i for i in vector.query_similar(keyword) if i not in found]
    for post in cache.get_posts_by_ids(db, semantic_ids):
        found.setdefault(post.id, post)
    if found:
        yield "partial", {
            "posts": [_serialize(p) for p in found.values()],
            "source": "cache",
        }

    tier_used = "cache"

    # Step 5: Tier 1 — public web search, no login required.
    if len(found) < f.max_posts:
        yield "progress", {"stage": "tier 1: public web search"}
        public_hits = await public_search.search_public(keyword, f.date_posted, f.max_posts)
        new_rows = cache.upsert_posts(db, public_hits, keyword)
        vector.add_posts(new_rows)
        for row in new_rows:
            found.setdefault(row.id, row)
        if new_rows:
            tier_used = "public"
            yield "partial", {
                "posts": [_serialize(p) for p in new_rows],
                "source": "public",
            }

    # Step 6: Tier 2 — logged-in browser, only when tier 1 was insufficient.
    need_tier2 = len(found) < settings.tier2_min_results
    logger.info(
        "tier selection: %d posts after cache+tier1 (threshold %d) -> tier 2 %s",
        len(found), settings.tier2_min_results, "REQUIRED" if need_tier2 else "skipped",
    )
    if need_tier2:
        guard.consume_search(db)  # raises QuotaExceededError at the cap
        post_budget = guard.remaining_post_budget(db)
        if post_budget == 0:
            raise QuotaExceededError(
                f"Daily post cap reached ({settings.daily_post_cap}). It resets at midnight."
            )
        url = url_builder.build_search_url(
            keyword, f.date_posted, f.sort_by, f.content_type, f.from_scope
        )
        yield "progress", {"stage": "fetching page 1", "detail": url}
        html = await browser_fetcher.fetch_search_page(url)

        yield "progress", {"stage": "extracting posts"}
        extracted = extractor.extract_posts(html, keyword)[: min(f.max_posts, post_budget)]
        new_rows = cache.upsert_posts(db, extracted, keyword)
        guard.record_posts(db, len(new_rows))
        vector.add_posts(new_rows)
        for row in new_rows:
            found.setdefault(row.id, row)
        tier_used = "linkedin"

    # Step 9: rank + digest.
    yield "progress", {"stage": "summarizing"}
    posts = summarizer.rank_posts([_serialize(p) for p in found.values()])[: f.max_posts]
    digest = await summarizer.summarize(keyword, posts, req.model)

    db.add(
        QueryLog(
            keyword=keyword,
            filters=json.dumps(f.model_dump()),
            tier_used=tier_used,
            result_count=len(posts),
        )
    )
    db.commit()

    yield "result", {
        "digest": digest,
        "posts": posts,
        "keyword": keyword,
        "from_cache": tier_used == "cache",
        "tier_used": tier_used,
        "quota": guard.get_quota(db).to_dict(),
    }


@router.post("/search")
async def search(req: SearchRequest, db: Session = Depends(get_db)) -> dict:
    try:
        async for event, data in _pipeline(req, db):
            if event == "result":
                return data
    except QuotaExceededError as exc:
        raise HTTPException(status_code=429, detail=str(exc)) from exc
    except NotLoggedInError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    raise HTTPException(status_code=500, detail="search pipeline produced no result")


def _sse(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data)}\n\n"


@router.get("/search/stream")
async def search_stream(
    keyword: str = Query(min_length=1, max_length=256),
    model: str = "",
    date_posted: DatePosted = "any",
    sort_by: Literal["date", "relevance"] = "date",
    content_type: Literal["any", "posts", "articles", "videos"] = "any",
    max_posts: int = Query(default=20, ge=1, le=100),
    from_scope: Literal["anyone", "following", "first"] = "anyone",
) -> StreamingResponse:
    req = SearchRequest(
        keyword=keyword,
        model=model,
        filters=SearchFilters(
            date_posted=date_posted,
            sort_by=sort_by,
            content_type=content_type,
            max_posts=max_posts,
            from_scope=from_scope,
        ),
    )

    async def event_stream() -> AsyncGenerator[str, None]:
        # Manual session: a Depends-scoped one can close before streaming ends.
        db = SessionLocal()
        try:
            async for event, data in _pipeline(req, db):
                yield _sse(event, data)
        except (QuotaExceededError, NotLoggedInError) as exc:
            yield _sse("failure", {"message": str(exc)})
        except Exception as exc:  # noqa: BLE001
            logger.exception("search stream failed")
            yield _sse("failure", {"message": f"Search failed: {exc}"})
        finally:
            db.close()

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
