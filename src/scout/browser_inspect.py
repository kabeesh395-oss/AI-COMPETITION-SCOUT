"""Read-only official-page inspector backed by Playwright.

This is optional and deliberately exposes no form-submit or account actions.
"""
from __future__ import annotations


def _safe_meta_description(page) -> str:
    meta = page.locator('meta[name="description"]')
    if meta.count() == 0:
        return ""
    return meta.first.get_attribute("content", timeout=2000) or ""


def inspect_page(url: str, timeout_ms: int = 20000) -> dict[str, str]:
    if not url.startswith(("https://", "http://")):
        raise ValueError("Only HTTP(S) URLs are allowed")
    try:
        from playwright.sync_api import sync_playwright
    except ImportError as exc:
        raise RuntimeError(
            "Playwright is not installed. Install optional browser extra: pip install -e \".[browser]\""
        ) from exc

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()
        try:
            page.goto(url, wait_until="domcontentloaded", timeout=timeout_ms)
            page.wait_for_timeout(800)
            return {
                "url": page.url,
                "title": page.title(),
                "description": _safe_meta_description(page),
                "text": page.locator("body").inner_text(timeout=5000)[:12000],
            }
        finally:
            browser.close()
