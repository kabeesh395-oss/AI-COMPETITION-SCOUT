"""Build a small public feed without copying personalized report fields."""
from __future__ import annotations

import argparse
import json
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

from .models import CLASSIFICATION_NEEDS_CONFIRMATION, CLASSIFICATION_VERIFIED

# Only public event routes. Never pass through userinfo, parameters or fragments.
EVENT_URL = re.compile(
    r"https://(?:"
    r"(?:www\.)?unstop\.com/(?:hackathons|competitions|quiz)/[a-z0-9-]+-\d+|"
    r"zindi\.africa/competitions/[a-z0-9-]+|"
    r"(?:www\.)?aicrowd\.com/challenges/[a-z0-9-]+|"
    r"(?:www\.)?drivendata\.org/competitions/(?:\d+|group)/[a-z0-9-]+|"
    r"[a-z0-9-]+\.(?:devpost\.com|devfolio\.co)"
    r")/?", re.I | re.ASCII,
)
TITLE = re.compile(r"[\w &'’.,:|!+()₹$%–—-]{1,160}")
CONTACT = re.compile(r"(?:\d[ ().+-]*){9}|\w\.\w{2,}|\b(?:phone|whatsapp|email|password|token)\b", re.I)
STATUSES = (CLASSIFICATION_VERIFIED, CLASSIFICATION_NEEDS_CONFIRMATION)


def public_entry(row: object, scanned: datetime) -> dict | None:
    if not isinstance(row, dict):
        return None
    status = row.get("classification")
    if status not in STATUSES:
        return None
    title = row.get("title")
    url = row.get("official_url") or row.get("url")
    deadline_iso = row.get("deadline_iso")
    if not all(isinstance(value, str) for value in (title, url, deadline_iso)):
        return None
    title = title.strip()
    url = re.split(r"[?#]", url, maxsplit=1)[0]
    if not TITLE.fullmatch(title) or not EVENT_URL.fullmatch(url):
        return None
    if CONTACT.search(title) or re.search(r"(?:\d-*){9}", url):
        return None
    try:
        deadline = datetime.fromisoformat(deadline_iso)
    except ValueError:
        return None
    if deadline.tzinfo is None or not scanned < deadline <= scanned + timedelta(days=90):
        return None
    return {
        "title": title,
        "url": url,
        "deadline_iso": deadline.astimezone(timezone.utc).isoformat(),
        "classification": status,
    }


def export(source: Path, destination: Path, now: datetime | None = None) -> int:
    # Keep the actual scan time even if rebuilding from a historical artifact.
    md = (source / "latest.md").read_text(encoding="utf-8")
    match = re.search(r"^- \*\*Generated at:\*\* (.+)$", md, re.M)
    if not match:
        raise ValueError("Missing report timestamp")
    scanned = datetime.strptime(match[1], "%Y-%m-%d %H:%M UTC").replace(tzinfo=timezone.utc)
    raw = json.loads((source / "latest.json").read_text(encoding="utf-8"))
    if not isinstance(raw, list) or not raw:
        raise ValueError("Expected a nonempty opportunity list")
    entries = [item for row in raw if (item := public_entry(row, scanned))]
    cutoff = now or datetime.now(timezone.utc)
    entries = [e for e in entries if datetime.fromisoformat(e["deadline_iso"]) > cutoff]
    if not entries:
        raise ValueError("No publishable events, retaining previous report")
    entries.sort(key=lambda e: (STATUSES.index(e["classification"]), e["deadline_iso"], e["title"]))
    if source.resolve() == destination.resolve():
        raise ValueError("Keep public output separate from full reports")
    destination.mkdir(parents=True, exist_ok=True)
    (destination / "latest.json").write_text(json_feed(scanned, entries), encoding="utf-8")
    (destination / "latest.md").write_text(markdown(scanned, entries), encoding="utf-8")
    return len(entries)


def json_feed(scanned: datetime, entries: list[dict]) -> str:
    feed = {"scanned_at": scanned.isoformat(), "opportunities": entries}
    return json.dumps(feed, indent=2, ensure_ascii=False) + "\n"


def markdown(scanned: datetime, entries: list[dict]) -> str:
    lines = [
        "# AI Competition Scout",
        "",
        f"Scanned {scanned:%Y-%m-%d %H:%M UTC} · {len(entries)} leads with deadlines in the next 90 days.",
        "",
        "Automated estimates. Check the linked rules for deadlines, fees and eligibility before applying.",
    ]
    for status in STATUSES:
        group = [e for e in entries if e["classification"] == status]
        if group:
            lines.extend(["", f"## {status} ({len(group)})", ""])
            for item in group:
                date = datetime.fromisoformat(item["deadline_iso"])
                lines.append(f"- {date:%Y-%m-%d %H:%M UTC} · [{item['title']}]({item['url']})")
    return "\n".join(lines) + "\n"


def validate(directory: Path) -> str:
    """Reject raw reports, extra fields or modified Markdown before publication."""
    raw = (directory / "latest.json").read_text(encoding="utf-8")
    feed = json.loads(raw)
    scanned = datetime.fromisoformat(feed["scanned_at"])
    entries = feed["opportunities"]
    if set(feed) != {"scanned_at", "opportunities"} or scanned.tzinfo != timezone.utc:
        raise ValueError("Unexpected feed metadata")
    if not isinstance(entries, list) or not entries or any(
        not isinstance(row, dict) or public_entry(row, scanned) != row for row in entries
    ):
        raise ValueError("Invalid public entry")
    # Parsing alone loses duplicate JSON keys, which could hide additional text.
    if raw != json_feed(scanned, entries):
        raise ValueError("Unexpected public JSON encoding")
    if (directory / "latest.md").read_text(encoding="utf-8") != markdown(scanned, entries):
        raise ValueError("Public reports disagree")
    return scanned.isoformat()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    print(f"Public shortlist: {export(args.source, args.destination)} opportunities")
