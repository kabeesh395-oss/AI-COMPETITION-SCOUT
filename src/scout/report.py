from __future__ import annotations

import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .models import (
    CLASSIFICATION_DEADLINE_PASSED,
    CLASSIFICATION_NEEDS_CONFIRMATION,
    CLASSIFICATION_NOT_ELIGIBLE,
    CLASSIFICATION_SUSPICIOUS,
    CLASSIFICATION_VERIFIED,
    VALID_CLASSIFICATIONS,
    Opportunity,
)
from .scanner import canonicalize_url
from .verifier import parse_deadline_datetime

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "reports"
DEFAULT_TRACKED_PATH = ROOT / "config" / "tracked_competitions.json"

BUCKET_FILENAMES: dict[str, str] = {
    CLASSIFICATION_VERIFIED: "verified.json",
    CLASSIFICATION_NEEDS_CONFIRMATION: "needs_confirmation.json",
    CLASSIFICATION_NOT_ELIGIBLE: "not_eligible.json",
    CLASSIFICATION_DEADLINE_PASSED: "deadline_passed.json",
    CLASSIFICATION_SUSPICIOUS: "suspicious_unverified.json",
}


def _safe_md_text(value: str) -> str:
    return value.replace("\r", " ").replace("\n", " ").replace("[", "\\[").replace("]", "\\]").strip()


def _safe_md_url(url: str) -> str:
    return url.replace(" ", "%20").replace("(", "%28").replace(")", "%29").strip()


def _format_deadline(item: Opportunity) -> str:
    if item.deadline_timezone and item.deadline_timezone not in item.deadline_signal:
        return f"{item.deadline_signal} ({item.deadline_timezone})"
    return item.deadline_signal or "unknown"


def _render_actionable_entry(index: int, item: Opportunity) -> list[str]:
    pack = item.application_pack or {}
    link = _safe_md_url(item.official_url or item.url)
    title = _safe_md_text(item.title)
    answers = pack.get("draft_application_answers") or {}
    pitch = pack.get("pitch_outline") or []
    checklist = pack.get("submission_checklist") or []
    improvements = item.required_improvements or pack.get("required_improvements") or []
    fresh_tag = " | **Fresh Repo Required**" if item.fresh_repo_required else ""

    lines = [
        f"### {index}. [{title}]({link})",
        f"- **Classification:** `{item.classification}` | **Score:** {item.score}/100 | **Category:** {item.category or 'General'} | **Source:** {item.source}{fresh_tag}",
        f"1. **Official registration link:** {link}",
        f"2. **Verified eligibility:** {item.eligibility_verified} (International: `{item.international_accepted}`, Mode: `{item.online_status}`, Team: `{item.team_requirement}`)",
        f"3. **Deadline with timezone:** {_format_deadline(item)}" + (f" (ISO: `{item.deadline_iso}`)" if item.deadline_iso else ""),
        f"4. **Entry fee:** {item.entry_fee or item.fee_signal}",
        f"5. **Project recommendation and reasoning:** **{item.recommended_project}** — {item.project_reasoning}",
        f"   - **Prizes / deliverables:** {item.prizes or 'Check official page'} | Deliverables: {', '.join(item.deliverables) or 'Check official rules'}",
        f"   - **IP / publicity terms:** {item.terms_and_ip or 'Review official rules before submitting'}",
        "6. **Required improvements:**",
    ]
    for imp in improvements:
        lines.append(f"   - {imp}")
    lines += [
        "7. **Draft project description:**",
        "   > " + (pack.get("draft_project_description", "").replace("\n", "\n   > ") or "Not generated."),
        "8. **Draft application answers:**",
    ]
    for q_key, ans in answers.items():
        label = q_key.split("_", 1)[-1].replace("_", " ").title()
        lines.append(f"   - **{label}:** {ans}")
    lines.append("9. **Pitch outline:**")
    if pitch:
        for bullet in pitch:
            lines.append(f"   - {bullet}")
    else:
        lines.append("   - N/A (not required for this format)")
    lines.append("10. **Submission checklist:**")
    for step in checklist:
        lines.append(f"   - {step}")
    lines.append("")
    return lines


def load_tracked_competitions(tracked_path: Path | None = None) -> list[dict[str, Any]]:
    """Load manually curated Phase 2/3 tracked competitions configuration."""
    path = tracked_path or DEFAULT_TRACKED_PATH
    if not path.is_file():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return [row for row in data if isinstance(row, dict)] if isinstance(data, list) else []
    except (OSError, json.JSONDecodeError):
        return []


def compute_scan_diff(items: list[Opportunity], history_dir: Path, today_str: str) -> dict[str, Any]:
    """Compare current scan opportunities against the latest earlier dated snapshot."""
    if not history_dir.is_dir():
        return {
            "previous_snapshot": None,
            "new_opportunities": [],
            "newly_verified": [],
            "downgraded_from_verified": [],
            "classification_deltas": {},
        }
    candidates = sorted(p for p in history_dir.glob("*.json") if p.stem < today_str)
    if not candidates:
        return {
            "previous_snapshot": None,
            "new_opportunities": [],
            "newly_verified": [],
            "downgraded_from_verified": [],
            "classification_deltas": {},
        }

    prev_path = candidates[-1]
    try:
        prev_payload = json.loads(prev_path.read_text(encoding="utf-8"))
        prev_items = prev_payload.get("opportunities", []) if isinstance(prev_payload, dict) else []
    except (OSError, json.JSONDecodeError):
        return {
            "previous_snapshot": prev_path.name,
            "new_opportunities": [],
            "newly_verified": [],
            "downgraded_from_verified": [],
            "classification_deltas": {},
        }

    prev_by_url: dict[str, dict[str, Any]] = {}
    for row in prev_items:
        if isinstance(row, dict):
            key = canonicalize_url(row.get("official_url") or row.get("url") or "")
            if key:
                prev_by_url[key] = row

    curr_by_url: dict[str, Opportunity] = {
        canonicalize_url(item.official_url or item.url): item for item in items
    }

    new_opportunities = [
        {"title": item.title, "url": item.official_url or item.url, "classification": item.classification}
        for key, item in curr_by_url.items()
        if key not in prev_by_url
    ]
    newly_verified = [
        {"title": item.title, "url": item.official_url or item.url}
        for key, item in curr_by_url.items()
        if item.classification == CLASSIFICATION_VERIFIED
        and (key not in prev_by_url or prev_by_url[key].get("classification") != CLASSIFICATION_VERIFIED)
    ]
    downgraded_from_verified = [
        {
            "title": row.get("title", ""),
            "url": row.get("official_url") or row.get("url", ""),
            "new_classification": curr_by_url[key].classification if key in curr_by_url else "absent_from_scan",
        }
        for key, row in prev_by_url.items()
        if row.get("classification") == CLASSIFICATION_VERIFIED
        and (key not in curr_by_url or curr_by_url[key].classification != CLASSIFICATION_VERIFIED)
    ]

    curr_counts = Counter(item.classification for item in items)
    prev_counts = Counter(row.get("classification", "") for row in prev_items if isinstance(row, dict))
    deltas = {
        label: curr_counts.get(label, 0) - prev_counts.get(label, 0)
        for label in VALID_CLASSIFICATIONS
        if curr_counts.get(label, 0) - prev_counts.get(label, 0) != 0
    }
    return {
        "previous_snapshot": prev_path.name,
        "new_opportunities": new_opportunities,
        "newly_verified": newly_verified,
        "downgraded_from_verified": downgraded_from_verified,
        "classification_deltas": deltas,
    }


def write_bucket_files(
    items: list[Opportunity],
    buckets_dir: Path,
    duplicate_records: list[dict[str, Any]] | None = None,
) -> dict[str, Path]:
    """Persist each classification and deduplicated records to separate JSON files."""
    buckets_dir.mkdir(parents=True, exist_ok=True)
    written: dict[str, Path] = {}
    for label, filename in BUCKET_FILENAMES.items():
        subset = [x.to_dict() for x in items if x.classification == label]
        dest = buckets_dir / filename
        dest.write_text(json.dumps(subset, indent=2, ensure_ascii=False), encoding="utf-8")
        written[label] = dest

    dup_path = buckets_dir / "duplicates.json"
    dup_path.write_text(json.dumps(duplicate_records or [], indent=2, ensure_ascii=False), encoding="utf-8")
    written["duplicates"] = dup_path
    return written


def _remaining_window_label(deadline_iso: str, now_dt: datetime) -> str:
    if not deadline_iso:
        return "unknown"
    dt: datetime | None = None
    try:
        dt = datetime.fromisoformat(deadline_iso.replace("Z", "+00:00"))
    except ValueError:
        iso, _, _ = parse_deadline_datetime(deadline_iso)
        if iso:
            dt = datetime.fromisoformat(iso.replace("Z", "+00:00"))
    if dt is None:
        return "unknown"
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    delta_hours = (dt.astimezone(timezone.utc) - now_dt.astimezone(timezone.utc)).total_seconds() / 3600.0
    if delta_hours < 0:
        return "EXPIRED"
    days = int(delta_hours // 24)
    if days <= 3:
        return f"{days}d left (URGENT)"
    return f"{days}d left"


def write_tracker_report(
    items: list[Opportunity],
    out_dir: Path,
    tracked_path: Path | None = None,
    now: datetime | None = None,
) -> tuple[Path, list[dict[str, Any]]]:
    """Generate a daily competition tracker summarizing deadlines, required work, status, and next actions."""
    now_dt = now or datetime.now(timezone.utc)
    tracked = load_tracked_competitions(tracked_path=tracked_path)
    by_url = {canonicalize_url(item.official_url or item.url): item for item in items}

    rows: list[dict[str, Any]] = []
    lines = [
        "# AI Competition Scout — Daily Participation Tracker",
        "",
        f"- **Updated at:** {now_dt.astimezone(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}",
        f"- **Tracked competitions:** **{len(tracked)}**",
        "- **Approval Policy:** Tracked entries never auto-register or submit; human approval required for every external action.",
        "",
    ]
    if not tracked:
        lines.append("No tracked competitions configured (`config/tracked_competitions.json`).\n")
        tracker_path = out_dir / "tracker.md"
        tracker_path.write_text("\n".join(lines), encoding="utf-8")
        return tracker_path, rows

    lines += [
        "| Priority | Competition | Deadline | Window | Live Scan Status | Workflow Status | Repo Policy | Next Action |",
        "| --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for entry in tracked:
        url = entry.get("url", "")
        live = by_url.get(canonicalize_url(url))
        live_cls = live.classification if live else "not_in_top_scan"
        dl_iso = (live.deadline_iso if live and live.deadline_iso else "") or entry.get("deadline_iso", "")
        window = _remaining_window_label(dl_iso, now_dt)
        title_md = f"[{_safe_md_text(entry.get('title', 'Untitled'))}]({_safe_md_url(url)})"
        row = {
            "priority": entry.get("priority", "-"),
            "title": entry.get("title", "Untitled"),
            "url": url,
            "deadline_label": (
                dl_iso if live and live.deadline_iso and dl_iso != entry.get("deadline_iso")
                else entry.get("deadline_label") or dl_iso or "unknown"
            ),
            "deadline_source": "live_scan" if live and live.deadline_iso else "tracked_entry",
            "window": window,
            "live_classification": live_cls,
            "status": entry.get("status", "tracked"),
            "repo_policy": entry.get("repo_policy", "verify_rules"),
            "recommended_project": entry.get("recommended_project", "-"),
            "required_work": entry.get("required_work", "-"),
            "next_action": entry.get("next_action", "-"),
        }
        rows.append(row)
        lines.append(
            f"| {row['priority']} | {title_md} | {row['deadline_label']} | `{window}` | `{live_cls}` | `{row['status']}` | `{row['repo_policy']}` | {row['next_action']} |"
        )
    lines += ["", "## Detailed Work Queue", ""]
    for row in rows:
        lines += [
            f"### {row['priority']} — {row['title']}",
            f"- **Recommended Project:** {row['recommended_project']} (`{row['repo_policy']}`)",
            f"- **Required Work:** {row['required_work']}",
            f"- **Next Action:** {row['next_action']}",
            "",
        ]
    tracker_path = out_dir / "tracker.md"
    tracker_path.write_text("\n".join(lines), encoding="utf-8")
    return tracker_path, rows


def write_reports(
    items: list[Opportunity],
    out_dir: Path | None = None,
    *,
    scan_stats: dict[str, Any] | None = None,
    tracked_path: Path | None = None,
    scan_date: datetime | None = None,
) -> tuple[Path, Path]:
    """Write structured JSON/Markdown reports, per-bucket JSONs, dated scan history, and tracker."""
    target_dir = out_dir or OUT
    target_dir.mkdir(parents=True, exist_ok=True)
    now_dt = scan_date or datetime.now(timezone.utc)
    today_str = now_dt.astimezone(timezone.utc).strftime("%Y-%m-%d")
    generated_at = now_dt.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    json_path = target_dir / "latest.json"
    md_path = target_dir / "latest.md"
    json_path.write_text(
        json.dumps([x.to_dict() for x in items], indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    counts = Counter(item.classification for item in items)
    history_dir = target_dir / "history"
    history_dir.mkdir(parents=True, exist_ok=True)
    diff = compute_scan_diff(items, history_dir, today_str)

    write_bucket_files(
        items,
        target_dir / "buckets",
        duplicate_records=(scan_stats or {}).get("duplicates"),
    )
    _, tracked_rows = write_tracker_report(items, target_dir, tracked_path=tracked_path, now=now_dt)

    snapshot_payload = {
        "generated_at": generated_at,
        "date": today_str,
        "counts": {label: counts.get(label, 0) for label in VALID_CLASSIFICATIONS},
        "scan_stats": scan_stats or {"unique_evaluated": len(items)},
        "diff_vs_previous": diff,
        "opportunities": [x.to_dict() for x in items],
    }
    (history_dir / f"{today_str}.json").write_text(
        json.dumps(snapshot_payload, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    dup_total = (scan_stats or {}).get("duplicates_removed_total", 0)
    raw_total = (scan_stats or {}).get("raw_discovered", len(items))
    lines = [
        "# AI Competition Scout — Latest Scan Report",
        "",
        f"- **Generated at:** {generated_at}",
        f"- **Total unique opportunities evaluated:** **{len(items)}** (raw discovered: `{raw_total}`, duplicates collapsed: `{dup_total}`)",
        "- **Profile:** 18-year-old B.Tech AI & ML undergraduate student (India) · Free-only · Solo preferred (team OK)",
        "- **Outputs:** `reports/latest.json`, `reports/tracker.md`, `reports/buckets/*.json`, `reports/history/{today}.json`".format(today=today_str),
        "",
        "> **Safety & Approval Notice:** Drafts are generated locally for review. Never submit applications, create accounts, pay fees, upload personal documents, or accept legal/publicity terms without explicit human approval.",
        "",
        "## Classification Summary",
        "| Classification | Count | Bucket Export |",
        "| --- | ---: | --- |",
    ]
    for label in VALID_CLASSIFICATIONS:
        lines.append(f"| {label} | {counts.get(label, 0)} | `buckets/{BUCKET_FILENAMES[label]}` |")
    lines.append(f"| Duplicates collapsed | {dup_total} | `buckets/duplicates.json` |")
    lines.append("")

    if diff.get("previous_snapshot"):
        lines += [
            f"## Scan History Diff (vs `{diff['previous_snapshot']}`)",
            f"- **New opportunities discovered:** {len(diff['new_opportunities'])}",
            f"- **Newly verified opportunities:** {len(diff['newly_verified'])}",
            f"- **Downgraded from previous Verified:** {len(diff['downgraded_from_verified'])}",
            "",
        ]

    if tracked_rows:
        lines += [
            "## Tracked Shortlist & Deadlines (`reports/tracker.md`)",
            "| Priority | Competition | Window | Live Status | Next Action |",
            "| --- | --- | --- | --- | --- |",
        ]
        for row in tracked_rows:
            lines.append(
                f"| {row['priority']} | {row['title']} | `{row['window']}` | `{row['live_classification']}` | {row['next_action']} |"
            )
        lines.append("")

    if not items:
        lines += [
            "No matching results were found. Check source availability and configuration in `config/sources.json`.",
            "",
        ]
        md_path.write_text("\n".join(lines), encoding="utf-8")
        return md_path, json_path

    verified = [x for x in items if x.classification == CLASSIFICATION_VERIFIED]
    confirm = [x for x in items if x.classification == CLASSIFICATION_NEEDS_CONFIRMATION]
    suspicious = [x for x in items if x.classification == CLASSIFICATION_SUSPICIOUS]
    not_eligible = [x for x in items if x.classification == CLASSIFICATION_NOT_ELIGIBLE]
    expired = [x for x in items if x.classification == CLASSIFICATION_DEADLINE_PASSED]

    lines.append("## 1. Verified Opportunities (Actionable Now)")
    if not verified:
        lines.append("No opportunities passed full official-rules verification in this scan.\n")
    else:
        for idx, item in enumerate(verified, 1):
            lines.extend(_render_actionable_entry(idx, item))

    lines.append("## 2. Needs Eligibility Confirmation")
    if not confirm:
        lines.append("None.\n")
    else:
        for idx, item in enumerate(confirm[:25], 1):
            lines.extend(_render_actionable_entry(idx, item))
        if len(confirm) > 25:
            lines.append(f"_Showing top 25 of {len(confirm)} items; see `reports/latest.json` for the complete list._\n")

    lines.append("## 3. Filtered / Unverified / Closed Leads")
    for heading, bucket in (
        ("Suspicious / Unverified Leads (RSS / News)", suspicious),
        ("Not Eligible (Filtered for Profile)", not_eligible),
        ("Deadline Passed", expired),
    ):
        lines.append(f"### {heading} ({len(bucket)})")
        if not bucket:
            lines.append("- None.\n")
            continue
        for item in bucket[:25]:
            link = _safe_md_url(item.official_url or item.url)
            title = _safe_md_text(item.title)
            lines.append(
                f"- [{title}]({link}) — *{item.source}* | Deadline: `{_format_deadline(item)}` | Reason: {item.eligibility_verified}"
            )
        if len(bucket) > 25:
            lines.append(f"- _...and {len(bucket) - 25} more in `reports/latest.json`._")
        lines.append("")

    md_path.write_text("\n".join(lines), encoding="utf-8")
    return md_path, json_path
