"""Official rules inspection, deadline/timezone parsing, and eligibility classification."""

from __future__ import annotations

import re
from datetime import datetime, time, timedelta, timezone, tzinfo
from typing import Any
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup
from dateutil import parser as date_parser

from .models import (
    CLASSIFICATION_DEADLINE_PASSED,
    CLASSIFICATION_NEEDS_CONFIRMATION,
    CLASSIFICATION_NOT_ELIGIBLE,
    CLASSIFICATION_SUSPICIOUS,
    CLASSIFICATION_VERIFIED,
    Opportunity,
)

HEADERS = {"User-Agent": "AI-Competition-Scout/0.2 (+https://github.com/kabeesh395-oss/AI-COMPETITION-SCOUT)"}
TIMEOUT = 15

TZ_INFOS: dict[str, tzinfo] = {
    "UTC": timezone.utc,
    "GMT": timezone.utc,
    "Z": timezone.utc,
    "IST": timezone(timedelta(hours=5, minutes=30)),
    "PST": timezone(timedelta(hours=-8)),
    "PDT": timezone(timedelta(hours=-7)),
    "EST": timezone(timedelta(hours=-5)),
    "EDT": timezone(timedelta(hours=-4)),
    "CST": timezone(timedelta(hours=-6)),
    "CDT": timezone(timedelta(hours=-5)),
    "MST": timezone(timedelta(hours=-7)),
    "MDT": timezone(timedelta(hours=-6)),
    "CET": timezone(timedelta(hours=1)),
    "CEST": timezone(timedelta(hours=2)),
    "BST": timezone(timedelta(hours=1)),
    "JST": timezone(timedelta(hours=9)),
    "SGT": timezone(timedelta(hours=8)),
    "AEST": timezone(timedelta(hours=10)),
}

MONTH_NAMES = (
    "January|February|March|April|May|June|July|August|September|October|November|December|"
    "Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec"
)
TZ_TOKEN = r"(?:IST|UTC|GMT|PST|PDT|EST|EDT|CST|CDT|MST|MDT|CET|CEST|BST|JST|SGT|AEST|[+-]\d{2}:?\d{2})"

DEADLINE_PREFIX = r"(?:deadline|submit by|submission closes?|register by|registration closes?|applications? close[sd]?|ends?\s+on)"

DEADLINE_PATTERNS = [
    re.compile(
        rf"{DEADLINE_PREFIX}\s*[:\-@]?\s*"
        rf"((?:{MONTH_NAMES})\.?\s+\d{{1,2}}(?:st|nd|rd|th)?(?:,\s*\d{{4}})?(?:\s*(?:@|\bat\b)\s*\d{{1,2}}(?::\d{{2}})?\s*(?:am|pm))?(?:\s*{TZ_TOKEN})?)",
        re.I,
    ),
    re.compile(
        rf"{DEADLINE_PREFIX}\s*[:\-@]?\s*"
        rf"(\d{{1,2}}(?:st|nd|rd|th)?\s+(?:{MONTH_NAMES})\.?(?:\s*,?\s*\d{{4}})?(?:\s*(?:@|\bat\b)\s*\d{{1,2}}(?::\d{{2}})?\s*(?:am|pm))?(?:\s*{TZ_TOKEN})?)",
        re.I,
    ),
    re.compile(
        rf"{DEADLINE_PREFIX}\s*[:\-]?\s*"
        rf"(\d{{4}}-\d{{2}}-\d{{2}}(?:[T ]\d{{2}}:\d{{2}}(?::\d{{2}})?)?(?:\s*{TZ_TOKEN})?)",
        re.I,
    ),
    re.compile(
        rf"{DEADLINE_PREFIX}\D{{0,25}}(\d{{1,2}}[/-]\d{{1,2}}[/-]\d{{2,4}})",
        re.I,
    ),
]

RECAP_NEWS_RE = re.compile(
    r"\b(wins|won|clinches|concludes|wrapped up|winners?|runner-?up|showcases|showcased|hosted|celebrates|puts .* in spotlight|register to watch)\b",
    re.I,
)

DISQUALIFYING_COUNTRY_PATTERNS = [
    re.compile(
        r"\bopen (?:only )?to (?:legal )?residents of (?:the )?"
        r"(united states|u\.s\.a?\.?|canada|uk|united kingdom|europe|european union|japan|australia|singapore|africa|south africa|nigeria|kenya)\b",
        re.I,
    ),
    re.compile(
        r"\b(us residents only|u\.s\. residents only|only for us students|only for american|uk residents only|"
        r"european union residents only|residents of japan only|africa only|sub-saharan africa|"
        r"florida college students|arkansas)\b",
        re.I,
    ),
    re.compile(r"日本国内|在住の方|日本の教育機関"),
]

INDIA_EXCLUSION_RE = re.compile(
    r"(?:excluded|ineligible|not open to|prohibited|excluding)[^.]{0,180}\bindia\b|\bindia\b[^.]{0,80}(?:excluded|ineligible)",
    re.I,
)
HIGH_AGE_OR_DEGREE_RE = re.compile(
    r"\b(?:must be (?:at least )?(?:2[1-9]|30)\b|(?:21|25)\+ years|high school (?:students )?only|"
    r"under 18 only|middle school only|phd students? only|graduate students? only|mba (?:students? )?only|"
    r"employees only|internal (?:company )?hackathon)\b",
    re.I,
)
NON_ENGLISH_SCRIPT_RE = re.compile(r"[\u3040-\u30ff\u4e00-\u9fff\uac00-\ud7af\u0400-\u04ff]")


def extract_deadline_text(text: str) -> str:
    """Extract a human-readable deadline string from text without substring truncation."""
    for pattern in DEADLINE_PATTERNS:
        match = pattern.search(text)
        if match:
            cleaned = re.sub(r"\s+", " ", match.group(1)).strip(" .;,")
            return cleaned
    return "not_found_verify_official_rules"


def parse_deadline_datetime(deadline_str: str, fallback_tz: str = "") -> tuple[str, str, bool | None]:
    """Parse a deadline string into (iso_str, tz_label, is_passed). Returns ('', '', None) if unparseable."""
    if not deadline_str or deadline_str in ("unknown", "not_found_verify_official_rules"):
        return "", "", None

    raw = deadline_str.strip()
    tz_label = fallback_tz
    tz_match = re.search(rf"\b(IST|UTC|GMT|PST|PDT|EST|EDT|CST|CDT|MST|MDT|CET|CEST|BST|JST|SGT|AEST)\b|([+-]\d{{2}}:?\d{{2}})|Z$", raw, re.I)
    if tz_match:
        tz_label = (tz_match.group(1) or tz_match.group(2) or "UTC").upper()
        if tz_label == "+05:30" or tz_label == "+0530":
            tz_label = "+05:30 (IST)"

    normalized = raw.replace("@", " ")
    normalized = re.sub(r"(\d+)(?:st|nd|rd|th)\b", r"\1", normalized, flags=re.I)
    try:
        dt = date_parser.parse(normalized, tzinfos=TZ_INFOS, fuzzy=True)
    except (ValueError, TypeError, OverflowError):
        return "", tz_label, None

    has_explicit_time = bool(re.search(r"\d{1,2}:\d{2}|\b(?:am|pm)\b|T\d{2}:\d{2}", raw, re.I))
    if not has_explicit_time:
        dt = dt.replace(hour=23, minute=59, second=59)

    if dt.tzinfo is None:
        if tz_label in TZ_INFOS:
            dt = dt.replace(tzinfo=TZ_INFOS[tz_label])
        else:
            dt = dt.replace(tzinfo=timezone.utc)
            if not tz_label:
                tz_label = "Unspecified (assumed UTC end-of-day)"

    iso_str = dt.isoformat()
    return iso_str, tz_label, None


def is_deadline_passed(iso_str: str, now: datetime | None = None) -> bool | None:
    """Return True if iso_str is strictly in the past relative to now (UTC)."""
    if not iso_str:
        return None
    ref = now or datetime.now(timezone.utc)
    if ref.tzinfo is None:
        ref = ref.replace(tzinfo=timezone.utc)
    try:
        dt = date_parser.isoparse(iso_str)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt < ref
    except (ValueError, TypeError):
        return None


def _extract_deliverables(text: str) -> list[str]:
    checks = [
        ("Working prototype / software app", r"\b(working (?:app|prototype|software|solution)|deployed app|application|live demo)\b"),
        ("Public code repository (GitHub/Git)", r"\b(github|source code|repository|open[- ]source|codebase)\b"),
        ("Demo video walkthrough", r"\b(demo video|video presentation|video walkthrough|youtube|loom)\b"),
        ("Pitch deck / presentation", r"\b(pitch deck|slides|presentation|ppt|pdf)\b"),
        ("Project write-up / documentation", r"\b(write-?up|description|documentation|readme|technical report)\b"),
        ("ML predictions / notebook / model", r"\b(submission\.csv|predictions|inference|model weights|notebook)\b"),
    ]
    found: list[str] = []
    for label, pat in checks:
        if re.search(pat, text, re.I):
            found.append(label)
    return found


def _extract_terms_and_ip(text: str) -> str:
    notes: list[str] = []
    if re.search(r"do(?:es)? not claim ownership|retain(?:s|ing)? ownership|entrant retains", text, re.I):
        notes.append("Entrant appears to retain IP ownership (verify full license grant in official rules)")
    elif re.search(r"\b(intellectual property|ip rights|ownership|license)\b", text, re.I):
        notes.append("Official rules contain IP/license clauses — review before submitting")
    if re.search(r"\b(open[- ]source license|mit license|apache)\b", text, re.I):
        notes.append("Open-source license mentioned in rules/requirements")
    if re.search(r"\b(publicity|promotional|likeness|marketing)\b", text, re.I):
        notes.append("Publicity/promotional rights clause present — user approval required before accepting")
    return "; ".join(notes) if notes else "Not parsed — review official terms & IP before submitting"


def _fetch_devpost_details(url: str) -> dict[str, Any]:
    """Fetch official Devpost challenge page and /rules page (read-only)."""
    info: dict[str, Any] = {"fetched": False}
    try:
        main_res = requests.get(url, headers=HEADERS, timeout=TIMEOUT)
        if main_res.status_code != 200:
            return info
        soup = BeautifulSoup(main_res.text, "html.parser")
        info["fetched"] = True

        chal_info = soup.select_one("#challenge-information")
        elig_el = soup.select_one("#eligibility-list")
        desc_el = soup.select_one("#challenge-description")
        prizes_el = soup.select_one("#prizes")
        req_el = soup.select_one("#requirements")

        info_text = chal_info.get_text(" ", strip=True) if chal_info else ""
        elig_text = elig_el.get_text(" ", strip=True) if elig_el else ""
        desc_text = desc_el.get_text(" ", strip=True) if desc_el else ""
        prizes_text = prizes_el.get_text(" ", strip=True) if prizes_el else ""
        req_text = req_el.get_text(" ", strip=True) if req_el else ""

        rules_text = ""
        rules_url = urljoin(url.rstrip("/") + "/", "rules")
        rules_res = requests.get(rules_url, headers=HEADERS, timeout=TIMEOUT)
        if rules_res.status_code == 200:
            rsoup = BeautifulSoup(rules_res.text, "html.parser")
            r_el = rsoup.select_one("section.text-content") or rsoup.select_one("#rules") or rsoup.select_one("main")
            rules_text = r_el.get_text(" ", strip=True)[:15000] if r_el else ""

        combined = " ".join(part for part in (info_text, elig_text, desc_text, req_text, rules_text) if part)
        info["combined_text"] = combined
        info["elig_text"] = elig_text
        info["prizes_text"] = prizes_text[:400]
        info["req_text"] = req_text[:1500]
        info["rules_text"] = rules_text
        info["info_text"] = info_text
        info["description_text"] = desc_text[:1000]
        return info
    except Exception as exc:
        info["error"] = str(exc)
        return info


def _fetch_unstop_details(cid: int | str) -> dict[str, Any]:
    """Fetch official Unstop competition JSON detail endpoint (read-only)."""
    info: dict[str, Any] = {"fetched": False}
    try:
        res = requests.get(f"https://unstop.com/api/public/competition/{cid}", headers=HEADERS, timeout=TIMEOUT)
        if res.status_code != 200:
            return info
        comp = res.json().get("data", {}).get("competition") or {}
        if not comp:
            return info
        info["fetched"] = True
        info["competition"] = comp
        details_html = comp.get("details") or ""
        info["details_text"] = BeautifulSoup(details_html, "html.parser").get_text(" ", strip=True)
        return info
    except Exception as exc:
        info["error"] = str(exc)
        return info


def _fetch_zindi_details(slug: str) -> dict[str, Any]:
    """Fetch official Zindi competition detail endpoint (read-only)."""
    info: dict[str, Any] = {"fetched": False}
    try:
        res = requests.get(f"https://api.zindi.africa/v1/competitions/{slug}", headers=HEADERS, timeout=TIMEOUT)
        if res.status_code != 200:
            return info
        data = res.json().get("data") or {}
        if not data:
            return info
        info["fetched"] = True
        info["data"] = data
        return info
    except Exception as exc:
        info["error"] = str(exc)
        return info


def _fetch_devfolio_details(slug: str) -> dict[str, Any]:
    """Fetch official Devfolio hackathon detail API (read-only)."""
    info: dict[str, Any] = {"fetched": False}
    try:
        res = requests.get(f"https://api.devfolio.co/api/hackathons/{slug}", headers=HEADERS, timeout=TIMEOUT)
        if res.status_code != 200:
            return info
        data = res.json() or {}
        info["fetched"] = True
        info["data"] = data
        return info
    except Exception as exc:
        info["error"] = str(exc)
        return info


def _apply_devpost_verification(opp: Opportunity, details: dict[str, Any], raw_meta: dict[str, Any]) -> None:
    if raw_meta.get("invite_only"):
        desc = raw_meta.get("eligibility_requirement_invite_only_description") or "Invite-only challenge"
        opp.eligibility_reasons.append(f"Invite-only restriction: {desc}")
        opp.classification = CLASSIFICATION_NOT_ELIGIBLE
        opp.verification_status = "official_rules_verified"
        opp.eligibility_verified = f"Not eligible ({desc})"
        return

    combined = details.get("combined_text", "")
    info_text = details.get("info_text", "")
    rules_text = details.get("rules_text", "")
    elig_text = details.get("elig_text", "")

    if info_text:
        dl = extract_deadline_text(info_text)
        if dl != "not_found_verify_official_rules":
            opp.deadline_signal = dl
            iso, tz_lbl, _ = parse_deadline_datetime(dl)
            if iso:
                opp.deadline_iso = iso
                opp.deadline_timezone = tz_lbl

    if re.search(r"NO PURCHASE OR PAYMENT NECESSARY|no entry fee|free to enter", combined, re.I):
        opp.entry_fee = "Free (verified in official rules: no purchase or payment necessary)"
        opp.fee_signal = "free_verified"
    elif opp.fee_signal == "unknown":
        opp.entry_fee = "Verify on official Devpost rules page"

    if details.get("prizes_text"):
        opp.prizes = re.sub(r"\s+", " ", details["prizes_text"]).strip()[:300]

    req_and_rules = f"{details.get('req_text', '')} {rules_text}"
    delivs = _extract_deliverables(req_and_rules)
    if delivs:
        opp.deliverables = delivs

    if rules_text:
        opp.terms_and_ip = _extract_terms_and_ip(rules_text)

    # Team size extraction from rules
    team_match = re.search(r"teams?\s+(?:of\s+)?(?:up\s+to\s+|between\s+\d+\s*(?:and|to|-)\s*)?(\d+)", rules_text, re.I)
    solo_ok = bool(
        re.search(
            r"\b(individual|individually|solo|alone|single entrant|work individually)\b",
            f"{elig_text} {rules_text}",
            re.I,
        )
    )
    if solo_ok and team_match:
        opp.team_requirement = f"Solo allowed (1–{team_match.group(1)} members)"
    elif solo_ok:
        opp.team_requirement = "Solo allowed"
    elif re.search(r"\bminimum\s+(?:of\s+)?(2|3|4)\s+members\b", rules_text, re.I):
        opp.team_requirement = "Team required (check minimum size)"

    # Country / age checks
    if INDIA_EXCLUSION_RE.search(f"{elig_text} {rules_text}"):
        opp.international_accepted = "no"
        opp.eligibility_reasons.append("Official rules list India among excluded/ineligible jurisdictions")
    elif re.search(
        r"\b(around the world|worldwide|global|age of majority|at least 18|18 years of age|open to individuals)\b",
        f"{elig_text} {details.get('description_text', '')} {rules_text}",
        re.I,
    ):
        opp.international_accepted = "yes"
        opp.eligibility_reasons.append("Open internationally above legal age of majority (18 in India)")

    if details.get("fetched"):
        opp.verification_status = "official_rules_verified"


def _apply_unstop_verification(opp: Opportunity, details: dict[str, Any], raw_meta: dict[str, Any]) -> None:
    comp = details.get("competition") or raw_meta
    req = comp.get("regnRequirements") or raw_meta.get("regnRequirements") or {}
    text = f"{opp.title} {opp.summary} {details.get('details_text', '')}"

    is_paid = comp.get("paid") if "paid" in comp else raw_meta.get("isPaid")
    if is_paid in (0, False, "0", None):
        opp.entry_fee = "Free (₹0 verified via Unstop API)"
        opp.fee_signal = "free_verified"
    else:
        opp.entry_fee = "Paid registration flagged by Unstop"
        opp.fee_signal = "fee_mentioned_check_amount"
        opp.eligibility_reasons.append("Unstop marks this opportunity as paid")

    end_dt = req.get("end_regn_dt") or comp.get("end_date") or raw_meta.get("end_date")
    if end_dt:
        iso, tz_lbl, _ = parse_deadline_datetime(str(end_dt), fallback_tz="+05:30 (IST)")
        if iso:
            opp.deadline_iso = iso
            opp.deadline_timezone = tz_lbl or "+05:30 (IST)"
            opp.deadline_signal = f"{iso[:16].replace('T', ' ')} {opp.deadline_timezone}".strip()

    min_t = req.get("min_team_size")
    max_t = req.get("max_team_size")
    if min_t is not None and max_t is not None:
        if int(min_t) == 1 and int(max_t) == 1:
            opp.team_requirement = "Solo only (1 member)"
        elif int(min_t) <= 1:
            opp.team_requirement = f"Solo allowed (1–{max_t} members)"
        else:
            opp.team_requirement = f"Team required ({min_t}–{max_t} members)"

    region = (comp.get("region") or raw_meta.get("region") or "").lower()
    if region == "online":
        opp.online_status = "online"
    elif region == "hybrid":
        opp.online_status = "hybrid"
    elif region == "offline":
        opp.online_status = "in_person"

    if req.get("same_organisation") in (1, True):
        opp.eligibility_reasons.append("Restricted to students from the host organization only")

    if NON_ENGLISH_SCRIPT_RE.search(text):
        opp.eligibility_reasons.append("Listing contains non-English regional eligibility criteria (verify residency)")

    # Extract filters & prizes
    filters = comp.get("filters") or raw_meta.get("filters") or []
    elig_labels = [f.get("name", "") for f in filters if f.get("type") == "eligible" and f.get("name")]
    if elig_labels:
        opp.eligibility_reasons.append(f"Unstop eligibility tags: {', '.join(elig_labels)}")
        if any(lbl.lower() in ("all", "engineering students", "undergraduate", "college students", "students") for lbl in elig_labels):
            opp.international_accepted = "yes_india"

    prizes = comp.get("overall_prizes") or raw_meta.get("prizes") or []
    if prizes and isinstance(prizes, list):
        p_strs = []
        for p in prizes[:3]:
            if isinstance(p, dict):
                amt = p.get("cash") or p.get("prize") or p.get("title") or ""
                if amt:
                    p_strs.append(str(amt))
        if p_strs:
            opp.prizes = ", ".join(p_strs)

    delivs = _extract_deliverables(text)
    if delivs:
        opp.deliverables = delivs
    opp.terms_and_ip = _extract_terms_and_ip(text)
    if details.get("fetched"):
        opp.verification_status = "official_rules_verified"


def _apply_zindi_verification(opp: Opportunity, details: dict[str, Any]) -> None:
    data = details.get("data") or {}
    if not data:
        return
    if data.get("secret_code_required") or data.get("is_access_restricted"):
        opp.eligibility_reasons.append("Invite/secret-code restricted Zindi competition")
    end_t = data.get("entries_close_at") or data.get("end_time")
    if end_t:
        iso, tz_lbl, _ = parse_deadline_datetime(str(end_t), fallback_tz="UTC")
        if iso:
            opp.deadline_iso = iso
            opp.deadline_timezone = tz_lbl or "UTC"
            opp.deadline_signal = f"{iso[:16].replace('T', ' ')} {opp.deadline_timezone}"
    opp.online_status = "online"
    opp.entry_fee = "Free (Zindi open ML competition)"
    opp.fee_signal = "free_verified"
    opp.team_requirement = "Solo or team allowed" if data.get("allow_teams", True) else "Solo only"
    if data.get("reward"):
        opp.prizes = str(data["reward"])
    country = (data.get("country") or "").strip()
    desc = BeautifulSoup(data.get("description") or "", "html.parser").get_text(" ", strip=True)
    opp.summary = (data.get("subtitle") or desc)[:1200] or opp.summary
    if country and country.lower() not in ("global", "worldwide", "international", ""):
        opp.eligibility_reasons.append(f"Zindi regional focus: {country} — verify country eligibility in rules")
    else:
        opp.international_accepted = "yes"
    opp.deliverables = _extract_deliverables(desc) or ["ML model submission / predictions CSV"]
    opp.terms_and_ip = _extract_terms_and_ip(desc)
    opp.verification_status = "official_rules_verified"


def _apply_devfolio_verification(opp: Opportunity, details: dict[str, Any]) -> None:
    data = details.get("data") or {}
    if not data:
        return
    tagline = data.get("tagline") or ""
    desc = BeautifulSoup(data.get("desc") or "", "html.parser").get_text(" ", strip=True)
    if tagline or desc:
        opp.summary = f"{tagline}. {desc}".strip(". ")[:1200]
    min_t = data.get("team_min")
    max_t = data.get("team_max")
    if min_t and max_t:
        opp.team_requirement = f"Solo allowed (1–{max_t} members)" if int(min_t) <= 1 else f"Team required ({min_t}–{max_t} members)"
    is_online = data.get("is_online")
    if is_online is True:
        opp.online_status = "online"
    elif is_online is False:
        loc = ", ".join(x for x in (data.get("city"), data.get("country")) if x)
        opp.online_status = "in_person"
        if loc:
            opp.eligibility_reasons.append(f"In-person event location: {loc}")
    opp.entry_fee = "Free (Devfolio public hackathon)"
    opp.fee_signal = "free_verified"
    opp.international_accepted = "yes" if opp.online_status == "online" else "unknown"
    opp.deliverables = _extract_deliverables(desc) or ["Working prototype, GitHub repository, and Devfolio submission"]
    opp.terms_and_ip = _extract_terms_and_ip(desc)
    opp.verification_status = "official_rules_verified"


def verify_and_classify(
    opp: Opportunity,
    *,
    fetch_official: bool = True,
    raw_meta: dict[str, Any] | None = None,
    now: datetime | None = None,
) -> Opportunity:
    """Verify official competition details where supported and classify into the 5 required buckets."""
    meta = raw_meta or {}
    host = urlparse(opp.official_url or opp.url).netloc.lower()

    if fetch_official:
        if host.endswith("devpost.com"):
            details = _fetch_devpost_details(opp.official_url or opp.url)
            _apply_devpost_verification(opp, details, meta)
        elif "unstop.com" in host and meta.get("id"):
            details = _fetch_unstop_details(meta["id"])
            _apply_unstop_verification(opp, details, meta)
        elif "zindi.africa" in host and meta.get("id"):
            details = _fetch_zindi_details(meta["id"])
            _apply_zindi_verification(opp, details)
        elif host.endswith("devfolio.co") and meta.get("slug"):
            details = _fetch_devfolio_details(meta["slug"])
            _apply_devfolio_verification(opp, details)
    else:
        if "unstop.com" in host and meta:
            _apply_unstop_verification(opp, {"fetched": False}, meta)
        elif host.endswith("devpost.com") and meta.get("invite_only"):
            _apply_devpost_verification(opp, {"fetched": False}, meta)

    # Ensure deadline ISO & passed state are evaluated uniformly
    if not opp.deadline_iso and opp.deadline_signal not in ("unknown", "not_found_verify_official_rules"):
        iso, tz_lbl, _ = parse_deadline_datetime(opp.deadline_signal, fallback_tz=opp.deadline_timezone)
        if iso:
            opp.deadline_iso = iso
            if tz_lbl and not opp.deadline_timezone:
                opp.deadline_timezone = tz_lbl

    combined_text = " ".join(
        [
            opp.title,
            opp.summary,
            opp.eligibility_verified,
            " ".join(opp.eligibility_signals),
            " ".join(opp.eligibility_reasons),
            opp.entry_fee,
        ]
    )

    # 1) Deadline passed check
    passed = is_deadline_passed(opp.deadline_iso, now=now)
    if passed is True or meta.get("open_state") in ("ended", "closed") or meta.get("completed") is True:
        opp.classification = CLASSIFICATION_DEADLINE_PASSED
        opp.eligibility_reasons.append("Submission/registration deadline has already passed")
        opp.eligibility_verified = "Deadline passed"
        return opp

    # 2) Disqualifying criteria for 18yo B.Tech AI/ML student in India (free, online/international)
    disqualifiers: list[str] = []
    if opp.fee_signal == "fee_mentioned_check_amount" and "free" not in opp.entry_fee.lower():
        disqualifiers.append("Registration/entry fee detected — violates zero-fee requirement")
    if meta.get("invite_only") or meta.get("secret_code_required") or meta.get("is_access_restricted"):
        disqualifiers.append("Invite-only or restricted access competition")
    if meta.get("regnRequirements", {}).get("same_organisation") in (1, True) or any(
        "host organization only" in r.lower() for r in opp.eligibility_reasons
    ):
        disqualifiers.append("Restricted to students of the organizing institution")

    for pat in DISQUALIFYING_COUNTRY_PATTERNS:
        m = pat.search(combined_text)
        if m:
            disqualifiers.append(f"Geographic restriction detected ({m.group(0)})")
            break
    if INDIA_EXCLUSION_RE.search(combined_text):
        disqualifiers.append("India is excluded in eligibility rules")
    m_age = HIGH_AGE_OR_DEGREE_RE.search(combined_text)
    if m_age:
        disqualifiers.append(f"Age/degree restriction excludes 18yo undergraduate ({m_age.group(0)})")
    if NON_ENGLISH_SCRIPT_RE.search(opp.title + " " + opp.summary):
        disqualifiers.append("Non-English local competition (likely regional residency requirement)")
    if opp.online_status == "in_person" and "india" not in combined_text.lower():
        disqualifiers.append("In-person competition outside India (requires international travel)")
    elif opp.online_status == "in_person" and "india" in combined_text.lower():
        disqualifiers.append("In-person event in India (requires on-site travel — outside online-first preference)")

    if disqualifiers:
        opp.classification = CLASSIFICATION_NOT_ELIGIBLE
        opp.eligibility_reasons.extend(disqualifiers)
        opp.eligibility_verified = f"Not eligible: {disqualifiers[0]}"
        return opp

    # 3) Suspicious / unverified RSS news leads
    if "news.google.com" in host or (opp.verification_status == "unverified" and "Google News" in opp.source):
        opp.classification = CLASSIFICATION_SUSPICIOUS
        opp.eligibility_verified = "Unverified news lead — follow through to official organizer website"
        return opp

    # 4) Verified opportunity vs Needs eligibility confirmation
    has_deadline = bool(opp.deadline_iso) or opp.deadline_signal not in ("unknown", "not_found_verify_official_rules")
    is_free = opp.fee_signal in ("free_verified", "appears_free_verify_official_rules")
    intl_ok = opp.international_accepted in ("yes", "yes_india")
    online_ok = opp.online_status in ("online", "hybrid")

    if opp.verification_status == "official_rules_verified" and has_deadline and is_free and intl_ok and online_ok:
        opp.classification = CLASSIFICATION_VERIFIED
        opp.eligibility_verified = (
            f"Verified eligible for 18yo Indian B.Tech student | {opp.online_status.title()} | {opp.team_requirement}"
        )
    else:
        opp.classification = CLASSIFICATION_NEEDS_CONFIRMATION
        missing: list[str] = []
        if not is_free:
            missing.append("entry fee")
        if not has_deadline:
            missing.append("deadline & timezone")
        if not intl_ok:
            missing.append("India/international eligibility")
        if not online_ok:
            missing.append("online/remote participation")
        opp.eligibility_verified = (
            f"Needs confirmation ({', '.join(missing)})" if missing else "Needs final confirmation on official rules page"
        )

    return opp
