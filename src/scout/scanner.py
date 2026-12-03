from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urljoin

import feedparser
import requests
from bs4 import BeautifulSoup

from .models import Opportunity

ROOT = Path(__file__).resolve().parents[2]
CONFIG = ROOT / "config" / "sources.json"
HEADERS = {"User-Agent": "AI-Competition-Scout/0.1 (+https://github.com/kabeesh395-oss/AI-COMPETITION-SCOUT)"}
TIMEOUT = 18

PROJECT_TERMS = {
    "STUDY-MATE": ["education", "edtech", "student", "learning", "study", "tutor", "exam", "document ai"],
    "Career Hub": ["career", "employability", "resume", "recruitment", "skills", "interview", "workforce"],
    "BENXAUTOMATION": ["video", "creator", "content", "media", "automation", "youtube", "clipping"],
    "Personal AI OS": ["agent", "artificial intelligence", "ai", "assistant", "automation", "multimodal"],
}
SIGNALS = {
    "India": ["india", "indian", "all india"],
    "online/remote": ["online", "remote", "virtual", "hybrid"],
    "student": ["student", "undergraduate", "college", "university", "campus"],
    "solo allowed (verify rules)": ["individual", "solo", "single participant", "team of one"],
}
COMPETITION_TERMS = re.compile(r"competition|challenge|hackathon|fellowship|innovation|prize|contest|award", re.I)


def load_sources() -> dict:
    return json.loads(CONFIG.read_text(encoding="utf-8"))


def _score(text: str) -> tuple[int, list[str], list[str]]:
    low = text.lower()
    matches = [name for name, terms in PROJECT_TERMS.items() if any(t in low for t in terms)]
    eligibility = [label for label, terms in SIGNALS.items() if any(t in low for t in terms)]
    score = min(100, len(matches) * 18 + len(eligibility) * 7)
    if any(word in low for word in ("free entry", "no entry fee", "no registration fee", "free to enter")):
        score += 12
    if any(word in low for word in ("deadline", "register", "registration open", "apply now")):
        score += 8
    return min(score, 100), matches, eligibility


def _fee(text: str) -> str:
    low = text.lower()
    if any(x in low for x in ("no entry fee", "no registration fee", "free entry", "free to enter")):
        return "appears_free_verify_official_rules"
    if re.search(r"registration fee|entry fee|application fee|₹\s?\d|\$\s?\d", low):
        return "fee_mentioned_check_amount"
    return "unknown"


def _deadline(text: str) -> str:
    patterns = [
        r"(?:deadline|register by|registration closes?|applications close)\D{0,25}([A-Z][a-z]+\s+\d{1,2}(?:,\s*\d{4})?)",
        r"(?:deadline|register by|registration closes?)\D{0,25}(\d{1,2}[/-]\d{1,2}[/-]\d{2,4})",
    ]
    for pattern in patterns:
        match = re.search(pattern, text, re.I)
        if match:
            return match.group(1)
    return "not_found_verify_official_rules"


def _make(title: str, url: str, source: str, summary: str = "", published: str = "") -> Opportunity | None:
    title = re.sub(r"\s+", " ", title).strip()
    if not title or not url.startswith(("http://", "https://")):
        return None
    text = f"{title} {summary}"
    if not COMPETITION_TERMS.search(text):
        return None
    score, matches, eligibility = _score(text)
    return Opportunity(
        title=title[:240], url=url, source=source, summary=summary[:1200],
        published=published, discovered_at=datetime.now(timezone.utc).isoformat(),
        score=score, project_matches=matches, eligibility_signals=eligibility,
        fee_signal=_fee(text), deadline_signal=_deadline(text),
        notes=["Discovery lead only; verify eligibility, fee, deadline and ownership on the official organizer page."],
    )


def scan_rss() -> list[Opportunity]:
    found: list[Opportunity] = []
    for source in load_sources().get("rss", []):
        try:
            feed = feedparser.parse(source["url"])
            for entry in feed.entries[:40]:
                summary = BeautifulSoup(entry.get("summary", ""), "html.parser").get_text(" ", strip=True)
                item = _make(entry.get("title", ""), entry.get("link", ""), source["name"], summary, entry.get("published", ""))
                if item:
                    found.append(item)
        except Exception as exc:
            print(f"[WARN] RSS source failed ({source.get('name')}): {exc}")
    return found


def scan_html() -> list[Opportunity]:
    found: list[Opportunity] = []
    for source in load_sources().get("html", []):
        try:
            response = requests.get(source["url"], headers=HEADERS, timeout=TIMEOUT)
            response.raise_for_status()
            soup = BeautifulSoup(response.text, "html.parser")
            for anchor in soup.select("a[href]"):
                title = anchor.get_text(" ", strip=True)
                if not COMPETITION_TERMS.search(title):
                    continue
                url = urljoin(source["url"], anchor.get("href", ""))
                context = anchor.parent.get_text(" ", strip=True) if anchor.parent else ""
                item = _make(title, url, source["name"], context)
                if item:
                    found.append(item)
        except Exception as exc:
            print(f"[WARN] HTML source failed ({source.get('name')}): {exc}")
    return found


def collect() -> list[Opportunity]:
    unique: dict[str, Opportunity] = {}
    for item in scan_rss() + scan_html():
        key = item.url.split("?")[0].rstrip("/").lower()
        if key not in unique or item.score > unique[key].score:
            unique[key] = item
    return sorted(unique.values(), key=lambda x: (x.score, x.published), reverse=True)
