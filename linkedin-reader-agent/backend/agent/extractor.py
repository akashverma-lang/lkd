"""Parse LinkedIn search-results HTML into structured post dicts.

LinkedIn's class names drift over time, so every selector lookup is
defensive: a post container that fails to parse is skipped, never fatal.
"""
import hashlib
import logging
import re
from datetime import datetime, timedelta

from bs4 import BeautifulSoup, Tag

logger = logging.getLogger(__name__)

_CONTAINER_SELECTORS = [
    "div.feed-shared-update-v2",
    "li.search-results__search-feed-update",
    "div[data-urn^='urn:li:activity']",
]

_RELATIVE_RE = re.compile(r"(\d+)\s*(mo|yr|[smhdw])\b")
_UNIT_TO_DELTA = {
    "s": timedelta(seconds=1),
    "m": timedelta(minutes=1),
    "h": timedelta(hours=1),
    "d": timedelta(days=1),
    "w": timedelta(weeks=1),
    "mo": timedelta(days=30),
    "yr": timedelta(days=365),
}


def _dedupe_repeated(text: str) -> str:
    # LinkedIn duplicates some labels for screen readers ("Jane DoeJane Doe").
    text = text.strip()
    half = len(text) // 2
    if half and text[:half].strip() == text[half:].strip():
        return text[:half].strip()
    return text


def parse_relative_time(raw: str) -> datetime | None:
    match = _RELATIVE_RE.search(raw)
    if not match:
        return None
    amount, unit = int(match.group(1)), match.group(2)
    return datetime.utcnow() - amount * _UNIT_TO_DELTA[unit]


def _parse_reactions(container: Tag) -> int:
    el = container.select_one(
        "span.social-details-social-counts__reactions-count, "
        "li.social-details-social-counts__reactions span[aria-hidden='true']"
    )
    if el is None:
        return 0
    digits = re.sub(r"[^\d]", "", el.get_text())
    return int(digits) if digits else 0


def _extract_one(container: Tag) -> dict | None:
    text_el = container.select_one(
        "div.update-components-text, span.break-words, div.feed-shared-inline-show-more-text"
    )
    text = text_el.get_text(" ", strip=True) if text_el else ""
    if not text:
        return None

    author_el = container.select_one(
        "span.update-components-actor__title, span.feed-shared-actor__title"
    )
    author = _dedupe_repeated(author_el.get_text(" ", strip=True)) if author_el else ""

    headline_el = container.select_one(
        "span.update-components-actor__description, span.feed-shared-actor__description"
    )
    headline = _dedupe_repeated(headline_el.get_text(" ", strip=True)) if headline_el else None

    sub_el = container.select_one(
        "span.update-components-actor__sub-description, span.feed-shared-actor__sub-description"
    )
    raw_time = sub_el.get_text(" ", strip=True) if sub_el else ""
    posted_at = parse_relative_time(raw_time)

    urn = container.get("data-urn") or ""
    if not urn:
        urn_el = container.select_one("[data-urn^='urn:li:activity']")
        urn = urn_el.get("data-urn") if urn_el else ""

    if urn:
        post_id = urn
        url = f"https://www.linkedin.com/feed/update/{urn}/"
    else:
        post_id = "li-" + hashlib.sha256((author + text).encode()).hexdigest()[:24]
        url = ""

    return {
        "id": post_id,
        "author": author,
        "headline": headline,
        "text": text,
        "posted_at": posted_at,
        "posted_at_raw": raw_time.split("•")[0].strip() or None,
        "reactions": _parse_reactions(container),
        "url": url,
        "source": "linkedin",
    }


def extract_posts(html: str, keyword: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    containers: list[Tag] = []
    for selector in _CONTAINER_SELECTORS:
        containers = soup.select(selector)
        if containers:
            break

    posts: list[dict] = []
    seen: set[str] = set()
    for container in containers:
        try:
            post = _extract_one(container)
        except Exception as exc:  # noqa: BLE001 — one bad container must not kill the batch
            logger.debug("skipping unparseable post container: %s", exc)
            continue
        if post and post["id"] not in seen:
            seen.add(post["id"])
            posts.append(post)

    logger.info("extracted %d posts for %r", len(posts), keyword)
    return posts
