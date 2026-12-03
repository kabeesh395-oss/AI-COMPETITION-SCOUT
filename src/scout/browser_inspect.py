"""Read-only official-page inspector backed by Playwright.

This is optional and deliberately exposes no form-submit or account actions.
"""
from __future__ import annotations

from playwright.sync_api import sync_playwright


def inspect_page(url: str, timeout_ms: int = 20000) -> dict[str, str]:
    if not url.startswith(("https://", "http://")):
        raise ValueError("Only HTTP(S) URLs are allowed")
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()
        try:
            page.goto(url, wait_until="domcontentloaded", timeout=timeout_ms)
            page.wait_for_timeout(800)
            return {
                "url": page.url,
                "title": page.title(),
                "description": page.locator('meta[name="description"]').get_attribute("content") or "",
                "text": page.locator("body").inner_text(timeout=5000)[:12000],
            }
        finally:
            browser.close()
