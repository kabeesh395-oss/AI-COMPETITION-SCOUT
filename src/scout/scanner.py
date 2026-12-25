from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import parse_qsl, urlencode, urljoin, urlparse, urlunparse

import feedparser
import requests
from bs4 import BeautifulSoup

from .drafter import enrich_with_application_pack
from .models import (
    CLASSIFICATION_DEADLINE_PASSED,
    CLASSIFICATION_NEEDS_CONFIRMATION,
    CLASSIFICATION_NOT_ELIGIBLE,
    CLASSIFICATION_SUSPICIOUS,
    CLASSIFICATION_VERIFIED,
    Opportunity,
)
from .projects import compile_term_pattern, score_projects
from .verifier import (
    RECAP_NEWS_RE,
    extract_deadline_text,
    parse_deadline_datetime,
    verify_and_classify,
)

ROOT = Path(__file__).resolve().parents[2]
CONFIG = ROOT / "config" / "sources.json"
HEADERS = {"User-Agent": "AI-Competition-Scout/0.2 (+https://github.com/kabeesh395-oss/AI-COMPETITION-SCOUT)"}
TIMEOUT = 18

SIGNALS = {
    "India": ["india", "indian", "all india"],
    "online/remote": ["online", "remote", "virtual", "hybrid"],
    "student": ["student", "students", "undergraduate", "b.tech", "btech", "college", "university", "campus"],
    "solo allowed (verify rules)": ["individual", "individuals", "solo", "single participant", "team of one"],
}
_SIGNAL_PATTERNS = {
    label: [compile_term_pattern(t) for t in terms]
    for label, terms in SIGNALS.items()
}

COMPETITION_TERMS = re.compile(
    r"\b(competition|challenge|hackathon|fellowship|innovation|prize|contest|award|startup|pitch|datathon|open[- ]source)\b",
    re.I,
)
TRACKING_PARAMS = {"utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content", "fbclid", "gclid", "oc", "ref"}

CLASSIFICATION_PRIORITY = {
    CLASSIFICATION_VERIFIED: 4,
    CLASSIFICATION_NEEDS_CONFIRMATION: 3,
    CLASSIFICATION_SUSPICIOUS: 2,
    CLASSIFICATION_NOT_ELIGIBLE: 1,
    CLASSIFICATION_DEADLINE_PASSED: 0,
}


def load_sources() -> dict[str, Any]:
    return json.loads(CONFIG.read_text(encoding="utf-8"))


def canonicalize_url(url: str) -> str:
    """Normalize URL for deduplication while preserving meaningful query identifiers."""
    parsed = urlparse(url.strip())
    scheme = (parsed.scheme or "https").lower()
    netloc = parsed.netloc.lower()
    if netloc.startswith("www."):
        netloc = netloc[4:]
    path = parsed.path.rstrip("/") or "/"
    filtered_q = [
        (k, v)
        for k, v in parse_qsl(parsed.query, keep_blank_values=False)
        if k.lower() not in TRACKING_PARAMS
    ]
    query = urlencode(sorted(filtered_q))
    return urlunparse((scheme, netloc, path, "", query, ""))


def _title_dedup_key(title: str) -> str:
    cleaned = re.sub(r"\s+-\s+[^-]+$", "", title).lower()
    cleaned = re.sub(r"[^a-z0-9]+", " ", cleaned).strip()
    return cleaned


def _infer_category(text: str, url: str = "") -> str:
    low = text.lower()
    if "/quiz/" in url.lower() or (re.search(r"\bquiz(?:off)?\b", low) and "hackathon" not in low):
        return "AI/ML Quiz"
    if any(k in low for k in ("startup", "entrepreneur", "pitch", "founder", "venture")):
        return "Startup & Entrepreneurship"
    if any(k in low for k in ("open source", "open-source", "gsoc", "github")):
        return "Open Source"
    if any(k in low for k in ("research", "paper", "science", "ieee", "acm", "zindi", "drivendata", "kaggle")):
        return "Research & AI/ML Challenge"
    if "hackathon" in low:
        return "Hackathon"
    if any(k in low for k in ("ai", "machine learning", "genai", "llm", "deep learning", "nlp")):
        return "AI/ML Competition"
    if any(k in low for k in ("showcase", "demo", "expo", "project")):
        return "Project Showcase"
    return "Student Innovation Challenge"


def _score(text: str) -> tuple[int, list[str], list[str]]:
    matches, project_scores = score_projects(text)
    eligibility = [label for label, pats in _SIGNAL_PATTERNS.items() if any(p.search(text) for p in pats)]
    best_project_pts = max(project_scores.values(), default=0)
    extra_matches = max(0, len(matches) - 1) * 6
    score = best_project_pts + extra_matches + len(eligibility) * 6
    low = text.lower()
    if any(word in low for word in ("free entry", "no entry fee", "no registration fee", "free to enter", "no purchase or payment")):
        score += 12
    if any(word in low for word in ("deadline", "register", "registration open", "apply now", "submissions open")):
        score += 8
    if re.search(r"\bquiz\b", low) and "hackathon" not in low:
        score = max(0, score - 12)
    return min(score, 100), matches, eligibility


def _fee(text: str) -> str:
    low = text.lower()
    if any(x in low for x in ("no entry fee", "no registration fee", "free entry", "free to enter", "no purchase or payment")):
        return "appears_free_verify_official_rules"
    if re.search(r"registration fee|entry fee|application fee|ticket price|₹\s?[1-9]\d*|\$\s?[1-9]\d*\s*(?:fee|entry|ticket)", low):
        return "fee_mentioned_check_amount"
    return "unknown"


def _deadline(text: str) -> str:
    return extract_deadline_text(text)


def _make(
    title: str,
    url: str,
    source: str,
    summary: str = "",
    published: str = "",
    *,
    allow_recap_filter: bool = True,
) -> Opportunity | None:
    title = re.sub(r"\s+", " ", title).strip()
    if not title or not url.startswith(("http://", "https://")):
        return None
    text = f"{title} {summary}"
    if not COMPETITION_TERMS.search(text):
        return None
    if allow_recap_filter and RECAP_NEWS_RE.search(title):
        return None

    score, matches, eligibility = _score(text)
    dl = _deadline(text)
    iso, tz_lbl, _ = parse_deadline_datetime(dl)
    online_status = "online" if "online/remote" in eligibility else "unknown"
    intl = "yes_india" if "India" in eligibility else "unknown"

    return Opportunity(
        title=title[:240],
        url=url,
        official_url=url,
        source=source,
        category=_infer_category(text, url),
        summary=summary[:1200],
        published=published,
        discovered_at=datetime.now(timezone.utc).isoformat(),
        score=score,
        project_matches=matches,
        eligibility_signals=eligibility,
        fee_signal=_fee(text),
        deadline_signal=dl,
        deadline_iso=iso,
        deadline_timezone=tz_lbl,
        online_status=online_status,
        international_accepted=intl,
        notes=["Discovery lead; verify eligibility, fee, deadline, and terms on the official organizer page."],
    )


def scan_rss() -> list[Opportunity]:
    return [opp for opp, _ in _scan_rss_with_meta()]


def _scan_rss_with_meta() -> list[tuple[Opportunity, dict[str, Any]]]:
    found: list[tuple[Opportunity, dict[str, Any]]] = []
    for source in load_sources().get("rss", []):
        try:
            response = requests.get(source["url"], headers=HEADERS, timeout=TIMEOUT)
            response.raise_for_status()
            feed = feedparser.parse(response.content)
            for entry in feed.entries[:35]:
                summary = BeautifulSoup(entry.get("summary", ""), "html.parser").get_text(" ", strip=True)
                link = entry.get("link", "")
                source_meta = entry.get("source")
                publisher = source_meta.get("title", "") if isinstance(source_meta, dict) else ""
                note = f"Publisher lead: {publisher}" if publisher else ""
                opp = _make(
                    entry.get("title", ""),
                    link,
                    source["name"],
                    summary,
                    entry.get("published", ""),
                )
                if opp:
                    if note:
                        opp.notes.append(note)
                    found.append((opp, {"rss_kind": source.get("kind", "discovery")}))
        except Exception as exc:
            print(f"[WARN] RSS source failed ({source.get('name')}): {exc}")
    return found


def scan_html() -> list[Opportunity]:
    return [opp for opp, _ in _scan_html_with_meta()]


def _scan_html_with_meta() -> list[tuple[Opportunity, dict[str, Any]]]:
    found: list[tuple[Opportunity, dict[str, Any]]] = []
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
                if not url.startswith(("http://", "https://")):
                    continue
                context = anchor.parent.get_text(" ", strip=True) if anchor.parent else ""
                item = _make(title, url, source["name"], context, allow_recap_filter=False)
                if item:
                    found.append((item, {}))
        except Exception as exc:
            print(f"[WARN] HTML source failed ({source.get('name')}): {exc}")
    return found


def _scan_devpost(source: dict[str, Any]) -> list[tuple[Opportunity, dict[str, Any]]]:
    found: list[tuple[Opportunity, dict[str, Any]]] = []
    pages = int(source.get("pages", 3))
    base_url = source["url"]
    for page in range(1, pages + 1):
        try:
            sep = "&" if "?" in base_url else "?"
            res = requests.get(f"{base_url}{sep}page={page}", headers=HEADERS, timeout=TIMEOUT)
            res.raise_for_status()
            for hack in res.json().get("hackathons", []):
                title = hack.get("title", "")
                url = hack.get("url", "")
                if not title or not url:
                    continue
                themes = ", ".join(t.get("name", "") for t in hack.get("themes", []) if t.get("name"))
                loc = (hack.get("displayed_location") or {}).get("location", "Online")
                period = hack.get("submission_period_dates", "")
                prize_html = hack.get("prize_amount", "")
                prize_clean = BeautifulSoup(prize_html, "html.parser").get_text("", strip=True)
                org = hack.get("organization_name", "")
                summary = f"Themes: {themes}. Location: {loc}. Submission period: {period}. Prizes: {prize_clean}."
                text = f"{title} {summary} {org} hackathon"
                score, matches, eligibility = _score(text)
                if "online" in loc.lower() and "online/remote" not in eligibility:
                    eligibility.append("online/remote")
                opp = Opportunity(
                    title=title[:240],
                    url=url,
                    official_url=url,
                    organizer=org,
                    source=source.get("name", "Devpost Public Hackathons"),
                    category=_infer_category(text, url),
                    summary=summary[:1200],
                    discovered_at=datetime.now(timezone.utc).isoformat(),
                    score=min(100, score + 10),
                    project_matches=matches,
                    eligibility_signals=eligibility,
                    fee_signal="unknown",
                    deadline_signal=period or "Check Devpost schedule",
                    online_status="online" if "online" in loc.lower() else "in_person",
                    prizes=prize_clean,
                    verification_status="platform_listing",
                    notes=["Direct Devpost public listing; official rules page checked when verification runs."],
                )
                found.append((opp, hack))
        except Exception as exc:
            print(f"[WARN] Devpost source failed (page {page}): {exc}")
            break
    return found


def _scan_unstop(source: dict[str, Any]) -> list[tuple[Opportunity, dict[str, Any]]]:
    found: list[tuple[Opportunity, dict[str, Any]]] = []
    queries = source.get("queries") or [
        {"opportunity": "hackathons", "searchTerm": ""},
        {"opportunity": "competitions", "searchTerm": "AI"},
        {"opportunity": "competitions", "searchTerm": "innovation"},
        {"opportunity": "competitions", "searchTerm": "startup"},
    ]
    per_page = int(source.get("per_page", 20))
    for q in queries:
        opp_type = q.get("opportunity", "hackathons")
        term = q.get("searchTerm", "")
        api_url = (
            f"https://unstop.com/api/public/opportunity/search-result"
            f"?opportunity={opp_type}&oppstatus=open&per_page={per_page}"
        )
        if term:
            api_url += f"&searchTerm={requests.utils.quote(term)}"
        try:
            res = requests.get(api_url, headers=HEADERS, timeout=TIMEOUT)
            res.raise_for_status()
            items = res.json().get("data", {}).get("data", [])
            for item in items:
                title = item.get("title", "")
                seo_url = item.get("seo_url") or (
                    f"https://unstop.com/{item['public_url']}" if item.get("public_url") else ""
                )
                if not title or not seo_url:
                    continue
                org = (item.get("organisation") or {}).get("name", "")
                region = (item.get("region") or "").lower()
                req = item.get("regnRequirements") or {}
                end_dt = req.get("end_regn_dt") or item.get("end_date") or ""
                min_t = req.get("min_team_size")
                max_t = req.get("max_team_size")
                tags = ", ".join(f.get("name", "") for f in (item.get("filters") or []) if f.get("name"))
                summary = (
                    f"Organizer: {org}. Mode: {region or 'unknown'}. Eligibility tags: {tags or 'Check page'}. "
                    f"Team size: {min_t or '?'}-{max_t or '?'}. Paid: {item.get('isPaid')}."
                )
                text = f"{title} {summary} {opp_type}"
                score, matches, eligibility = _score(text)
                if region in ("online", "hybrid") and "online/remote" not in eligibility:
                    eligibility.append("online/remote")
                if min_t == 1 and "solo allowed (verify rules)" not in eligibility:
                    eligibility.append("solo allowed (verify rules)")
                iso, tz_lbl, _ = parse_deadline_datetime(str(end_dt), fallback_tz="+05:30 (IST)")
                opp = Opportunity(
                    title=title[:240],
                    url=seo_url,
                    official_url=seo_url,
                    organizer=org,
                    source=source.get("name", "Unstop Public Opportunities"),
                    category=_infer_category(text, seo_url),
                    summary=summary[:1200],
                    discovered_at=datetime.now(timezone.utc).isoformat(),
                    score=min(100, score + (10 if not item.get("isPaid") else 0)),
                    project_matches=matches,
                    eligibility_signals=eligibility,
                    fee_signal="free_verified" if item.get("isPaid") is False else "fee_mentioned_check_amount",
                    entry_fee="Free (₹0 via Unstop)" if item.get("isPaid") is False else "Paid registration",
                    deadline_signal=f"{iso[:16].replace('T', ' ')} {tz_lbl}".strip() if iso else str(end_dt),
                    deadline_iso=iso,
                    deadline_timezone=tz_lbl,
                    online_status="online" if region == "online" else ("hybrid" if region == "hybrid" else ("in_person" if region == "offline" else "unknown")),
                    verification_status="platform_listing",
                    notes=["Direct Unstop official listing; full competition details checked during verification."],
                )
                found.append((opp, item))
        except Exception as exc:
            print(f"[WARN] Unstop source failed ({opp_type}/{term}): {exc}")
    return found


def _scan_devfolio(source: dict[str, Any]) -> list[tuple[Opportunity, dict[str, Any]]]:
    found: list[tuple[Opportunity, dict[str, Any]]] = []
    try:
        res = requests.get(source["url"], headers=HEADERS, timeout=TIMEOUT)
        res.raise_for_status()
        nd = BeautifulSoup(res.text, "html.parser").select_one("script#__NEXT_DATA__")
        if not nd or not nd.string:
            return found
        data = json.loads(nd.string)
        queries = data.get("props", {}).get("pageProps", {}).get("dehydratedState", {}).get("queries", [])
        payload = queries[0].get("state", {}).get("data", {}) if queries else {}
        for bucket in ("open_hackathons", "upcoming_hackathons"):
            for h in payload.get(bucket, []):
                name = h.get("name", "")
                slug = h.get("slug", "")
                if not name or not slug:
                    continue
                official_url = f"https://{slug}.devfolio.co/"
                reg_ends = (h.get("settings") or {}).get("reg_ends_at") or h.get("ends_at") or ""
                is_online = h.get("is_online")
                summary = f"Devfolio {bucket.replace('_', ' ')}. Online: {is_online}. Registration closes: {reg_ends}."
                text = f"{name} {summary} hackathon"
                score, matches, eligibility = _score(text)
                if is_online and "online/remote" not in eligibility:
                    eligibility.append("online/remote")
                iso, tz_lbl, _ = parse_deadline_datetime(str(reg_ends), fallback_tz="UTC")
                opp = Opportunity(
                    title=name[:240],
                    url=official_url,
                    official_url=official_url,
                    source=source.get("name", "Devfolio Hackathons"),
                    category="Hackathon",
                    summary=summary[:1200],
                    discovered_at=datetime.now(timezone.utc).isoformat(),
                    score=min(100, score + 8),
                    project_matches=matches,
                    eligibility_signals=eligibility,
                    fee_signal="appears_free_verify_official_rules",
                    entry_fee="Free (Devfolio public hackathon)",
                    deadline_signal=f"{iso[:16].replace('T', ' ')} {tz_lbl}".strip() if iso else str(reg_ends),
                    deadline_iso=iso,
                    deadline_timezone=tz_lbl,
                    online_status="online" if is_online else "in_person",
                    international_accepted="unknown",
                    verification_status="platform_listing",
                    notes=["Direct Devfolio listing; details verified via Devfolio API."],
                )
                found.append((opp, h))
    except Exception as exc:
        print(f"[WARN] Devfolio source failed: {exc}")
    return found


def _scan_zindi(source: dict[str, Any]) -> list[tuple[Opportunity, dict[str, Any]]]:
    found: list[tuple[Opportunity, dict[str, Any]]] = []
    try:
        res = requests.get(source["url"], headers=HEADERS, timeout=TIMEOUT)
        res.raise_for_status()
        for item in res.json().get("data", []):
            cid = item.get("id", "")
            title = item.get("title", "")
            if not cid or not title:
                continue
            url = f"https://zindi.africa/competitions/{cid}"
            end_t = item.get("entries_close_at") or item.get("end_time") or ""
            reward = item.get("reward", "")
            subtitle = item.get("subtitle", "")
            summary = f"{subtitle} Reward: {reward}. Ends: {end_t}.".strip()
            text = f"{title} {summary} ai ml competition online"
            score, matches, eligibility = _score(text)
            if "online/remote" not in eligibility:
                eligibility.append("online/remote")
            iso, tz_lbl, _ = parse_deadline_datetime(str(end_t), fallback_tz="UTC")
            opp = Opportunity(
                title=title[:240],
                url=url,
                official_url=url,
                source=source.get("name", "Zindi AI Competitions"),
                category="Research & AI/ML Challenge",
                summary=summary[:1200],
                discovered_at=datetime.now(timezone.utc).isoformat(),
                score=min(100, score + 10),
                project_matches=matches,
                eligibility_signals=eligibility,
                fee_signal="free_verified",
                entry_fee="Free (Zindi open competition)",
                deadline_signal=f"{iso[:16].replace('T', ' ')} {tz_lbl}".strip() if iso else str(end_t),
                deadline_iso=iso,
                deadline_timezone=tz_lbl,
                prizes=str(reward),
                online_status="online",
                verification_status="platform_listing",
                notes=["Direct Zindi AI/ML competition listing."],
            )
            found.append((opp, item))
    except Exception as exc:
        print(f"[WARN] Zindi source failed: {exc}")
    return found


def _scan_drivendata(source: dict[str, Any]) -> list[tuple[Opportunity, dict[str, Any]]]:
    found: list[tuple[Opportunity, dict[str, Any]]] = []
    try:
        res = requests.get(source["url"], headers=HEADERS, timeout=TIMEOUT)
        res.raise_for_status()
        soup = BeautifulSoup(res.text, "html.parser")
        seen_urls: set[str] = set()
        for card in soup.select(".competition-tile, .card, article, [class*='competition']"):
            txt = re.sub(r"\s+", " ", card.get_text(" ", strip=True))
            if len(txt) > 900 or ("$" not in txt and "prize" not in txt.lower() and "open" not in txt.lower()):
                continue
            anchor = card.select_one('a[href*="/competitions/"]')
            if not anchor:
                continue
            href = anchor.get("href", "")
            if "/search" in href or href.rstrip("/") == "/competitions":
                continue
            full_url = urljoin(source["url"], href)
            if not full_url.startswith(("http://", "https://")) or full_url in seen_urls:
                continue
            seen_urls.add(full_url)
            title = anchor.get_text(" ", strip=True)
            if not title or title.lower() in ("competitions", "view competition"):
                heading = card.select_one("h2, h3, h4, .title")
                title = heading.get_text(" ", strip=True) if heading else ""
            if not title:
                continue
            completed = "completed" in txt.lower() or "closed" in txt.lower()
            text = f"{title} {txt} online ai ml data science competition"
            score, matches, eligibility = _score(text)
            if "online/remote" not in eligibility:
                eligibility.append("online/remote")
            opp = Opportunity(
                title=title[:240],
                url=full_url,
                official_url=full_url,
                source=source.get("name", "DrivenData Competitions"),
                category="Research & AI/ML Challenge",
                summary=txt[:1200],
                discovered_at=datetime.now(timezone.utc).isoformat(),
                score=min(100, score + 10),
                project_matches=matches,
                eligibility_signals=eligibility,
                fee_signal="appears_free_verify_official_rules",
                entry_fee="Free (verify DrivenData official rules)",
                deadline_signal=extract_deadline_text(txt),
                online_status="online",
                international_accepted="unknown",
                verification_status="platform_listing",
                notes=["Direct DrivenData listing; check official rules for country eligibility."],
            )
            found.append((opp, {"completed": completed}))
    except Exception as exc:
        print(f"[WARN] DrivenData source failed: {exc}")
    return found


def _scan_aicrowd(source: dict[str, Any]) -> list[tuple[Opportunity, dict[str, Any]]]:
    found: list[tuple[Opportunity, dict[str, Any]]] = []
    try:
        res = requests.get(source["url"], headers=HEADERS, timeout=TIMEOUT)
        res.raise_for_status()
        soup = BeautifulSoup(res.text, "html.parser")
        seen: set[str] = set()
        for anchor in soup.select('a[href^="/challenges/"]'):
            title = anchor.get_text(" ", strip=True)
            if not title or re.search(r"^(?:phase|round|final|final-evaluations)\b|:?\s*completed$|leaderboard", title, re.I):
                continue
            full_url = urljoin(source["url"], anchor.get("href", ""))
            if not full_url.startswith(("http://", "https://")) or full_url in seen:
                continue
            seen.add(full_url)
            context = anchor.parent.parent.get_text(" ", strip=True) if anchor.parent and anchor.parent.parent else title
            completed = "completed" in context.lower() or "ended" in context.lower()
            if completed:
                continue
            text = f"{title} {context} ai challenge online"
            score, matches, eligibility = _score(text)
            opp = Opportunity(
                title=title[:240],
                url=full_url,
                official_url=full_url,
                source=source.get("name", "AIcrowd Challenges"),
                category="Research & AI/ML Challenge",
                summary=context[:1200],
                discovered_at=datetime.now(timezone.utc).isoformat(),
                score=score,
                project_matches=matches,
                eligibility_signals=eligibility,
                fee_signal="appears_free_verify_official_rules",
                deadline_signal=extract_deadline_text(context),
                online_status="online",
                verification_status="platform_listing",
                notes=["Direct AIcrowd listing; verify phase status and rules."],
            )
            found.append((opp, {"completed": completed}))
    except Exception as exc:
        print(f"[WARN] AIcrowd source failed: {exc}")
    return found


def scan_platforms() -> list[tuple[Opportunity, dict[str, Any]]]:
    """Scan configured structured official competition platforms."""
    found: list[tuple[Opportunity, dict[str, Any]]] = []
    for source in load_sources().get("platforms", []):
        kind = source.get("kind", "").lower()
        if kind == "devpost":
            found.extend(_scan_devpost(source))
        elif kind == "unstop":
            found.extend(_scan_unstop(source))
        elif kind == "devfolio":
            found.extend(_scan_devfolio(source))
        elif kind == "zindi":
            found.extend(_scan_zindi(source))
        elif kind == "drivendata":
            found.extend(_scan_drivendata(source))
        elif kind == "aicrowd":
            found.extend(_scan_aicrowd(source))
    return found


def _dedup_entry(
    reason: str, dropped: Opportunity, kept: Opportunity
) -> dict[str, str]:
    return {
        "reason": reason,
        "dropped_title": dropped.title,
        "dropped_url": dropped.official_url or dropped.url,
        "dropped_source": dropped.source,
        "kept_title": kept.title,
        "kept_url": kept.official_url or kept.url,
        "kept_source": kept.source,
    }


def collect_with_stats(
    verify_official: bool = True,
    max_verify: int = 85,
    now: datetime | None = None,
) -> tuple[list[Opportunity], dict[str, Any]]:
    """Discover, deduplicate, verify eligibility, draft packs, and return scan telemetry."""
    raw_pairs = scan_platforms() + _scan_html_with_meta() + _scan_rss_with_meta()
    duplicate_records: list[dict[str, str]] = []
    dup_by_url = 0
    dup_by_title = 0

    # Deduplicate by canonical URL first, then normalized title
    by_url: dict[str, tuple[Opportunity, dict[str, Any]]] = {}
    for opp, meta in raw_pairs:
        key = canonicalize_url(opp.official_url or opp.url)
        existing = by_url.get(key)
        if existing is None:
            by_url[key] = (opp, meta)
            continue
        dup_by_url += 1
        if (opp.score, opp.verification_status != "unverified") > (
            existing[0].score,
            existing[0].verification_status != "unverified",
        ):
            duplicate_records.append(_dedup_entry("canonical_url", existing[0], opp))
            by_url[key] = (opp, meta)
        else:
            duplicate_records.append(_dedup_entry("canonical_url", opp, existing[0]))

    by_title: dict[str, tuple[Opportunity, dict[str, Any]]] = {}
    for opp, meta in by_url.values():
        tkey = _title_dedup_key(opp.title)
        existing = by_title.get(tkey)
        if existing is None:
            by_title[tkey] = (opp, meta)
            continue
        dup_by_title += 1
        if (opp.verification_status != "unverified", opp.score) > (
            existing[0].verification_status != "unverified",
            existing[0].score,
        ):
            duplicate_records.append(_dedup_entry("normalized_title", existing[0], opp))
            by_title[tkey] = (opp, meta)
        else:
            duplicate_records.append(_dedup_entry("normalized_title", opp, existing[0]))

    # Prioritize non-quiz platform items for polite official-page verification before quizzes
    candidates = sorted(
        by_title.values(),
        key=lambda pair: (
            pair[0].verification_status != "unverified",
            pair[0].category != "AI/ML Quiz",
            pair[0].online_status != "in_person",
            pair[0].score,
        ),
        reverse=True,
    )

    results: list[Opportunity] = []
    verified_fetches = 0
    for opp, meta in candidates:
        should_fetch = (
            verify_official
            and verified_fetches < max_verify
            and opp.verification_status != "unverified"
        )
        if should_fetch:
            verified_fetches += 1
        verify_and_classify(opp, fetch_official=should_fetch, raw_meta=meta, now=now)
        enrich_with_application_pack(opp)
        results.append(opp)

    sorted_results = sorted(
        results,
        key=lambda x: (
            CLASSIFICATION_PRIORITY.get(x.classification, 0),
            x.category != "AI/ML Quiz",
            x.score,
            x.published,
        ),
        reverse=True,
    )
    stats: dict[str, Any] = {
        "raw_discovered": len(raw_pairs),
        "duplicates_removed_by_url": dup_by_url,
        "duplicates_removed_by_title": dup_by_title,
        "duplicates_removed_total": dup_by_url + dup_by_title,
        "unique_evaluated": len(sorted_results),
        "duplicates": duplicate_records,
    }
    return sorted_results, stats


def collect(
    verify_official: bool = True,
    max_verify: int = 85,
    now: datetime | None = None,
) -> list[Opportunity]:
    """Discover, deduplicate, verify eligibility, and draft application packs."""
    items, _ = collect_with_stats(verify_official=verify_official, max_verify=max_verify, now=now)
    return items
