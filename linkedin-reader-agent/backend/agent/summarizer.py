"""Rank posts (recency + engagement, in code) and produce an LLM digest."""
import logging
import math
from datetime import datetime

from llm.client import complete

logger = logging.getLogger(__name__)

_SYSTEM = (
    "You summarize LinkedIn posts for a reader. Given numbered posts about a "
    "topic, write a digest of 3-6 sentences: the main themes, any notable "
    "announcements, and which posts ([n] references) are most worth reading. "
    "Plain text only, no markdown headers."
)


def _score(post: dict) -> float:
    posted = post.get("posted_at")
    if isinstance(posted, str):
        try:
            posted = datetime.fromisoformat(posted)
        except ValueError:
            posted = None
    age_hours = (
        (datetime.utcnow() - posted).total_seconds() / 3600 if posted else 24 * 14
    )
    recency = 1.0 / (1.0 + age_hours / 24.0)
    engagement = 0.2 * math.log1p(post.get("reactions", 0))
    return recency + engagement


def rank_posts(posts: list[dict]) -> list[dict]:
    return sorted(posts, key=_score, reverse=True)


def _fallback_digest(keyword: str, posts: list[dict]) -> str:
    authors = ", ".join(dict.fromkeys(p["author"] for p in posts[:5] if p["author"]))
    return (
        f"Found {len(posts)} posts about \"{keyword}\". "
        f"Top voices: {authors or 'various authors'}. "
        "(LLM digest unavailable — showing posts ranked by recency and engagement.)"
    )


async def summarize(keyword: str, posts: list[dict], model: str) -> str:
    if not posts:
        return f"No posts found for \"{keyword}\" within the selected filters."
    excerpt = "\n\n".join(
        f"[{i + 1}] {p['author']} ({p.get('posted_at_raw') or 'recently'}, "
        f"{p.get('reactions', 0)} reactions): {p['text'][:400]}"
        for i, p in enumerate(posts[:10])
    )
    try:
        return await complete(model, _SYSTEM, f"Topic: {keyword}\n\nPosts:\n{excerpt}")
    except Exception as exc:  # noqa: BLE001
        logger.warning("summarizer LLM failed, using fallback digest: %s", exc)
        return _fallback_digest(keyword, posts)
