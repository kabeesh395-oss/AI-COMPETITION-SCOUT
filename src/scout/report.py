from __future__ import annotations

import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from .models import (
    CLASSIFICATION_DEADLINE_PASSED,
    CLASSIFICATION_NEEDS_CONFIRMATION,
    CLASSIFICATION_NOT_ELIGIBLE,
    CLASSIFICATION_SUSPICIOUS,
    CLASSIFICATION_VERIFIED,
    VALID_CLASSIFICATIONS,
    Opportunity,
)

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "reports"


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


def write_reports(items: list[Opportunity], out_dir: Path | None = None) -> tuple[Path, Path]:
    """Write structured JSON and Markdown competition reports."""
    target_dir = out_dir or OUT
    target_dir.mkdir(parents=True, exist_ok=True)
    json_path = target_dir / "latest.json"
    md_path = target_dir / "latest.md"
    json_path.write_text(
        json.dumps([x.to_dict() for x in items], indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    counts = Counter(item.classification for item in items)
    generated_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    lines = [
        "# AI Competition Scout — Latest Scan Report",
        "",
        f"- **Generated at:** {generated_at}",
        f"- **Total unique opportunities evaluated:** **{len(items)}**",
        "- **Profile:** 18-year-old B.Tech AI & ML undergraduate student (India) · Free-only · Solo preferred (team OK)",
        "",
        "> **Safety & Approval Notice:** Drafts are generated locally for review. Never submit applications, create accounts, pay fees, upload personal documents, or accept legal/publicity terms without explicit human approval.",
        "",
        "## Classification Summary",
        "| Classification | Count |",
        "| --- | ---: |",
    ]
    for label in VALID_CLASSIFICATIONS:
        lines.append(f"| {label} | {counts.get(label, 0)} |")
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
