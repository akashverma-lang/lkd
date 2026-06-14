"""One-time manual LinkedIn login.

Opens the persistent browser profile so YOU can log in by hand. This script
only navigates and waits — it never reads, stores, or types credentials.
The session cookie persists in BROWSER_PROFILE_DIR for future runs.

Usage:  python login_helper.py
"""
import os

from playwright.sync_api import sync_playwright

from config import get_settings


def main() -> None:
    settings = get_settings()
    profile_dir = os.path.abspath(settings.browser_profile_dir)
    os.makedirs(profile_dir, exist_ok=True)

    with sync_playwright() as p:
        context = p.chromium.launch_persistent_context(
            profile_dir, headless=False, viewport={"width": 1280, "height": 900}
        )
        page = context.pages[0] if context.pages else context.new_page()
        page.goto("https://www.linkedin.com/login", wait_until="domcontentloaded")
        print(
            "\nA browser window is open. Log in to LinkedIn there manually.\n"
            "When you can see your feed, come back here and press Enter."
        )
        input("Press Enter to close the browser and save the session... ")
        context.close()
    print(f"Done. Session saved in {profile_dir}")


if __name__ == "__main__":
    main()
