"""Tier 1 (preferred): login-free public web search for LinkedIn posts.

Uses DuckDuckGo's HTML endpoint (free, no API key) with a
`site:linkedin.com/posts "<keyword>"` query. Only when this returns too few
results does the pipeline escalate to Tier 2 (logged-in browser); that
decision is made and logged in the search route.
"""
import hashlib
import logging
from urllib.parse import parse_qs, unquote, urlparse

import httpx
from bs4 import BeautifulSoup

logger = logging.getLogger(__name__)

_DDG_HTML = "https://html.duckduckgo.com/html/"
_DATE_TO_DF = {"past-24h": "d", "past-week": "w", "past-month": "m"}
_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"
    )
}


def _unwrap_redirect(href: str) -> str:
    # DDG result links are often //duckduckgo.com/l/?uddg=<encoded-target>
    if "duckduckgo.com/l/" in href:
        target = parse_qs(urlparse(href).query).get("uddg")
        if target:
            return unquote(target[0])
    return href


async def search_public(
    keyword: str, date_posted: str = "any", limit: int = 20
) -> list[dict]:
    params = {"q": f'site:linkedin.com/posts "{keyword}"'}
    if date_posted in _DATE_TO_DF:
        params["df"] = _DATE_TO_DF[date_posted]

    try:
        async with httpx.AsyncClient(timeout=20, follow_redirects=True) as client:
            resp = await client.get(_DDG_HTML, params=params, headers=_HEADERS)
            resp.raise_for_status()
    except httpx.HTTPError as exc:
        logger.warning("tier 1 public search failed: %s", exc)
        return []

    soup = BeautifulSoup(resp.text, "lxml")
    results: list[dict] = []
    for block in soup.select("div.result"):
        link = block.select_one("a.result__a")
        if link is None or not link.get("href"):
            continue
        url = _unwrap_redirect(link["href"])
        if "linkedin.com/posts" not in url:
            continue
        title = link.get_text(" ", strip=True)
        snippet_el = block.select_one(".result__snippet")
        # DDG titles for LinkedIn posts look like "Jane Doe on LinkedIn: ..."
        author = title.split(" on LinkedIn")[0].strip() if " on LinkedIn" in title else ""
        results.append(
            {
                "id": "pub-" + hashlib.sha256(url.encode()).hexdigest()[:24],
                "author": author or title[:120],
                "headline": None,
                "text": snippet_el.get_text(" ", strip=True) if snippet_el else title,
                "posted_at": None,
                "posted_at_raw": None,
                "reactions": 0,
                "url": url,
                "source": "public",
            }
        )
        if len(results) >= limit:
            break

    logger.info("tier 1: public search returned %d results for %r", len(results), keyword)
    return results
