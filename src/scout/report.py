import json
from pathlib import Path

from .models import Opportunity

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "reports"


def write_reports(items: list[Opportunity]) -> tuple[Path, Path]:
    OUT.mkdir(parents=True, exist_ok=True)
    json_path = OUT / "latest.json"
    md_path = OUT / "latest.md"
    json_path.write_text(json.dumps([x.to_dict() for x in items], indent=2, ensure_ascii=False), encoding="utf-8")
    lines = [
        "# AI Competition Scout — latest scan", "",
        f"Discovered opportunities: **{len(items)}**", "",
        "> Discovery only. Every result is unverified until its official rules page is checked. Do not submit without explicit approval.", "",
    ]
    if not items:
        lines += ["No matching results were found. Check source availability and add trusted sources in config/sources.json."]
    for index, item in enumerate(items, 1):
        lines += [
            f"## {index}. [{item.title}]({item.url})",
            f"- **Relevance score:** {item.score}/100",
            f"- **Project fit:** {', '.join(item.project_matches) or 'Not clear from listing'}",
            f"- **Eligibility clues:** {', '.join(item.eligibility_signals) or 'Not found'}",
            f"- **Fee clue:** {item.fee_signal}",
            f"- **Deadline clue:** {item.deadline_signal}",
            f"- **Source:** {item.source}",
            f"- **Verification:** {item.verification_status}",
            f"- **Summary:** {item.summary or 'No summary supplied'}",
            "",
        ]
    md_path.write_text("\n".join(lines), encoding="utf-8")
    return md_path, json_path
