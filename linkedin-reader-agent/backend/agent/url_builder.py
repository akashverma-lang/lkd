"""Build a LinkedIn native content-search URL from structured filters."""
from urllib.parse import quote, urlencode

BASE_URL = "https://www.linkedin.com/search/results/content/"

# LinkedIn wraps facet values in literal double quotes in the query string.
_DATE_POSTED = {
    "past-24h": '"past-24h"',
    "past-week": '"past-week"',
    "past-month": '"past-month"',
}
_SORT_BY = {
    "date": '"date_posted"',
    "relevance": '"relevance"',
}


def build_search_url(
    keyword: str,
    date_posted: str = "any",
    sort_by: str = "date",
    content_type: str = "any",
    from_scope: str = "anyone",
) -> str:
    params: dict[str, str] = {"keywords": keyword}
    if date_posted in _DATE_POSTED:
        params["datePosted"] = _DATE_POSTED[date_posted]
    params["sortBy"] = _SORT_BY.get(sort_by, _SORT_BY["date"])
    if content_type == "videos":
        params["contentType"] = '"videos"'
    # "articles" has no stable URL facet on the content vertical, and the
    # from-member/following facets require member URNs, which we deliberately
    # never collect (own-data-only rule). Those filters degrade to "any".
    return BASE_URL + "?" + urlencode(params, quote_via=quote)
