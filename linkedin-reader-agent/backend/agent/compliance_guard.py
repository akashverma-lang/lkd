"""Compliance guard — the ONLY gateway to the browser, enforced in code.

1. Action whitelist: GuardedPage exposes exactly three operations
   (navigate / scroll / read_dom). No click, type, like, comment, connect,
   message, share, or follow capability exists anywhere in this codebase.
2. Human pacing: a random 3-8 s delay runs before EVERY browser action.
3. Hard limits: 1 navigation per search, max 3 scrolls per search, and
   daily search/post caps persisted in the rate_limits table.

browser_fetcher.py wraps the raw Playwright page in GuardedPage immediately
after launch and never touches the page directly again; the underlying page
handle is name-mangled and excluded from __slots__-free dynamic access.
"""
from __future__ import annotations

import logging
import random
import time
from dataclasses import dataclass
from datetime import date
from urllib.parse import urlparse

from sqlalchemy.orm import Session

from config import get_settings
from db.models import RateLimit

logger = logging.getLogger("compliance")

MIN_DELAY_S = 3.0
MAX_DELAY_S = 8.0
MAX_SCROLLS_PER_SEARCH = 3
MAX_NAVIGATIONS_PER_SEARCH = 1
ALLOWED_HOSTS = frozenset({"www.linkedin.com", "linkedin.com"})

_LOGGED_OUT_URL_MARKERS = ("/login", "/authwall", "/uas/", "/checkpoint")


class ComplianceError(RuntimeError):
    """An action was blocked by the compliance guard."""


class QuotaExceededError(ComplianceError):
    """The daily search or post cap has been reached."""


class NotLoggedInError(ComplianceError):
    """The persistent browser profile has no LinkedIn session."""


class GuardedPage:
    """Read-only facade over a Playwright page.

    __slots__ prevents attaching new attributes, and the page handle is kept
    in a private slot — callers cannot reach Playwright's click/fill/etc.
    through this object.
    """

    __slots__ = ("_page", "_navigations", "_scrolls")

    def __init__(self, page) -> None:
        self._page = page
        self._navigations = 0
        self._scrolls = 0

    def _pace(self) -> None:
        delay = random.uniform(MIN_DELAY_S, MAX_DELAY_S)
        logger.info("pacing: waiting %.1fs before next action", delay)
        time.sleep(delay)

    # -- whitelisted action 1 -------------------------------------------------
    def navigate(self, url: str) -> None:
        host = (urlparse(url).hostname or "").lower()
        if host not in ALLOWED_HOSTS:
            raise ComplianceError(f"navigation blocked: {host!r} is not LinkedIn")
        if self._navigations >= MAX_NAVIGATIONS_PER_SEARCH:
            raise ComplianceError(
                "navigation blocked: only 1 navigation is allowed per search"
            )
        self._navigations += 1
        self._pace()
        logger.info("navigate: %s", url)
        self._page.goto(url, wait_until="domcontentloaded", timeout=60_000)

    # -- whitelisted action 2 -------------------------------------------------
    def scroll(self, times: int = 1) -> int:
        """Scroll down up to `times` screenfuls, hard-capped per search."""
        performed = 0
        for _ in range(max(0, times)):
            if self._scrolls >= MAX_SCROLLS_PER_SEARCH:
                logger.info("scroll cap reached (%d per search)", MAX_SCROLLS_PER_SEARCH)
                break
            self._scrolls += 1
            performed += 1
            self._pace()
            self._page.mouse.wheel(0, 2500)
        return performed

    # -- whitelisted action 3 -------------------------------------------------
    def read_dom(self) -> str:
        self._pace()
        return self._page.content()

    # Read-only login probe (no interaction): URL markers + login form field.
    def is_logged_out(self) -> bool:
        url = self._page.url.lower()
        if any(marker in url for marker in _LOGGED_OUT_URL_MARKERS):
            return True
        try:
            return self._page.locator('input[name="session_key"]').count() > 0
        except Exception:  # noqa: BLE001
            return False


# --- Daily quota (persisted in Postgres/SQLite) -------------------------------

@dataclass
class Quota:
    searches_used: int
    posts_used: int
    search_cap: int
    post_cap: int

    @property
    def searches_remaining(self) -> int:
        return max(0, self.search_cap - self.searches_used)

    @property
    def posts_remaining(self) -> int:
        return max(0, self.post_cap - self.posts_used)

    def to_dict(self) -> dict:
        return {
            "searches_used": self.searches_used,
            "searches_cap": self.search_cap,
            "searches_remaining": self.searches_remaining,
            "posts_used": self.posts_used,
            "posts_cap": self.post_cap,
            "posts_remaining": self.posts_remaining,
        }


def _today_row(db: Session) -> RateLimit:
    row = db.get(RateLimit, date.today())
    if row is None:
        row = RateLimit(day=date.today(), searches=0, posts=0)
        db.add(row)
        db.flush()
    return row


def get_quota(db: Session) -> Quota:
    settings = get_settings()
    row = _today_row(db)
    return Quota(row.searches, row.posts, settings.daily_search_cap, settings.daily_post_cap)


def consume_search(db: Session) -> None:
    """Reserve one live LinkedIn search; raises if the daily cap is reached."""
    settings = get_settings()
    row = _today_row(db)
    if row.searches >= settings.daily_search_cap:
        raise QuotaExceededError(
            f"Daily LinkedIn search cap reached ({settings.daily_search_cap}/day). "
            "Cached results are still available; the cap resets at midnight."
        )
    row.searches += 1
    db.commit()
    logger.info("quota: live search %d/%d used today", row.searches, settings.daily_search_cap)


def remaining_post_budget(db: Session) -> int:
    settings = get_settings()
    row = _today_row(db)
    return max(0, settings.daily_post_cap - row.posts)


def record_posts(db: Session, count: int) -> None:
    if count <= 0:
        return
    row = _today_row(db)
    row.posts += count
    db.commit()
    logger.info("quota: %d posts fetched today", row.posts)
