"""Playwright persistent-context fetcher (Tier 2).

Headed Chromium with a persistent user-data dir: the user logs in manually
once (see login_helper.py) and the session cookie lives only in that profile.
The raw page is wrapped in GuardedPage immediately — every action goes
through the compliance guard's whitelist and pacing.

Playwright's sync API runs in a worker thread (asyncio.to_thread) so the
3-8 s pacing sleeps never block the FastAPI event loop, and Windows event-loop
subprocess quirks are avoided.
"""
import asyncio
import logging
import os

from playwright.sync_api import sync_playwright

from agent.compliance_guard import (
    MAX_SCROLLS_PER_SEARCH,
    GuardedPage,
    NotLoggedInError,
)
from config import get_settings

logger = logging.getLogger(__name__)

LOGIN_INSTRUCTIONS = (
    "No LinkedIn session found in the browser profile. "
    "Run `python login_helper.py` from the backend folder, log in manually in "
    "the browser window that opens (this tool never types credentials), then "
    "retry your search."
)


def _fetch_sync(url: str, scrolls: int) -> str:
    settings = get_settings()
    profile_dir = os.path.abspath(settings.browser_profile_dir)
    os.makedirs(profile_dir, exist_ok=True)

    with sync_playwright() as p:
        context = p.chromium.launch_persistent_context(
            profile_dir,
            headless=False,  # headed by design — see compliance rules
            viewport={"width": 1280, "height": 900},
        )
        try:
            page = context.pages[0] if context.pages else context.new_page()
            guarded = GuardedPage(page)
            del page  # from here on, only the guarded facade is used

            guarded.navigate(url)
            if guarded.is_logged_out():
                raise NotLoggedInError(LOGIN_INSTRUCTIONS)

            guarded.scroll(scrolls)
            return guarded.read_dom()
        finally:
            context.close()


async def fetch_search_page(url: str, scrolls: int = MAX_SCROLLS_PER_SEARCH) -> str:
    """Navigate to one LinkedIn search URL and return the page HTML."""
    return await asyncio.to_thread(_fetch_sync, url, min(scrolls, MAX_SCROLLS_PER_SEARCH))
