import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path

import pytest

from scout.models import CLASSIFICATION_NEEDS_CONFIRMATION, CLASSIFICATION_VERIFIED, Opportunity
from scout.public_report import export, public_entry, validate
from scout.report import write_reports

ROOT = Path(__file__).resolve().parents[1]
SCAN = datetime(2026, 12, 23, 8, 58, tzinfo=timezone.utc)
URL = "https://zindi.africa/competitions/ai-challenge"


def opportunity(**changes):
    row = Opportunity(
        title="AI Challenge", url=URL, source="Platform", classification=CLASSIFICATION_VERIFIED,
        deadline_iso="2027-01-02T01:30:00+05:30",
        application_pack={"draft": "PRIVATE"}, notes=["PRIVATE"], project_reasoning="PRIVATE",
        eligibility_verified="PRIVATE", summary="PRIVATE",
    )
    for key, value in changes.items():
        setattr(row, key, value)
    return row


def generate(tmp_path, items, scan=SCAN):
    source = tmp_path / "full"
    md, _ = write_reports(items, source)
    lines = md.read_text().splitlines()
    lines[2] = f"- **Generated at:** {scan:%Y-%m-%d %H:%M UTC}"
    md.write_text("\n".join(lines))
    public = tmp_path / "public"
    export(source, public, now=SCAN)
    return public


def test_only_allowed_fields_and_no_drafts(tmp_path):
    public = generate(tmp_path, [
        opportunity(official_url=URL + "?email=PRIVATE#PRIVATE"),
        opportunity(title="New Event", url="https://event.devpost.com/",
                    classification=CLASSIFICATION_NEEDS_CONFIRMATION),
    ])
    assert validate(public) == SCAN.isoformat()
    for path in public.iterdir():
        assert "PRIVATE" not in path.read_text()
        assert "Profile" not in path.read_text()
    feed = json.loads((public / "latest.json").read_text())
    assert feed["opportunities"][0] == {
        "title": "AI Challenge", "url": URL, "classification": CLASSIFICATION_VERIFIED,
        "deadline_iso": "2027-01-01T20:00:00+00:00",
    }
    assert len(feed["opportunities"]) == 2
    assert CLASSIFICATION_NEEDS_CONFIRMATION in (public / "latest.md").read_text()


@pytest.mark.parametrize("changes", [
    {"title": "Call 98765 43210"}, {"title": "test@example.org"},
    {"title": "Test](https://example.org)"}, {"title": "Event\n# Ignore"},
    {"url": "https://unstop.com.example.org/hackathons/test-234"},
    {"url": "https://name:pass@demo.devpost.com/"},
    {"url": "https://demo.devpost.com/profile/private"},
    {"url": "https://zindi.africa/competitions/call-9876543210"},
    {"url": "http://demo.devpost.com/"}, {"url": "javascript:alert(1)"},
    {"classification": "Not eligible"}, {"classification": "Suspicious/unverified"},
    {"deadline_iso": "2026-12-23T08:58:00Z"}, {"deadline_iso": "2031-01-01T00:00:00Z"},
    {"deadline_iso": "2026-12-25"}, {"deadline_iso": "unknown"},
])
def test_unsafe_or_stale_lead_excluded(changes):
    assert public_entry(opportunity(**changes).to_dict(), SCAN) is None


def test_no_empty_replacement(tmp_path):
    public = generate(tmp_path, [opportunity()])
    before = {f.name: f.read_bytes() for f in public.iterdir()}
    for items in ([], [opportunity(title="unsafe@example.com")]):
        with pytest.raises(ValueError):
            generate(tmp_path, items)
    assert before == {f.name: f.read_bytes() for f in public.iterdir()}


def test_hidden_duplicate_field_rejected(tmp_path):
    public = generate(tmp_path, [opportunity()])
    path = public / "latest.json"
    path.write_text(path.read_text().replace('"title":', '"title": "PRIVATE", "title":'))
    with pytest.raises(ValueError):
        validate(public)


def test_publish_local_only(tmp_path):
    # The script runs against an isolated local bare repository, never GitHub.
    remote = tmp_path / "remote.git"
    work = tmp_path / "checkout"
    work.mkdir()
    (work / "src").symlink_to(ROOT / "src", target_is_directory=True)

    def run(*args, check=True):
        return subprocess.run(args, cwd=work, capture_output=True, check=check, text=True)

    run("git", "init", "--bare", str(remote))
    run("git", "init", "-b", "main")
    run("git", "remote", "add", "origin", str(remote))
    public = generate(tmp_path, [opportunity()])
    (public / "do-not-upload.txt").write_text("PRIVATE")
    publish = ("bash", str(ROOT / "scripts/publish-report.sh"), str(public))
    git = ("git", "--git-dir", str(remote))
    run(*publish)
    assert run(*git, "branch", "--format=%(refname:short)").stdout.strip() == "public-reports"
    assert run(*git, "ls-tree", "--name-only", "public-reports").stdout.splitlines() == [
        "latest.json", "latest.md",
    ]
    run(*publish)
    generate(tmp_path, [opportunity(title="New Event")], SCAN.replace(day=24))
    run(*publish)
    generate(tmp_path, [opportunity()])
    run(*publish)
    assert run(*git, "rev-list", "--count", "public-reports").stdout.strip() == "2"
    assert "New Event" in run(*git, "show", "public-reports:latest.md").stdout
    for filename in ("latest.md", "latest.json"):
        generate(tmp_path, [opportunity()], SCAN.replace(day=25))
        path = public / filename
        path.write_text(path.read_text().replace("AI Challenge", "PRIVATE"))
        assert run(*publish, check=False).returncode != 0
    assert run(*git, "rev-list", "--count", "public-reports").stdout.strip() == "2"

def test_malformed_rows_do_not_hide_valid_opportunities(tmp_path):
    source = tmp_path / "full"
    source.mkdir()
    raw = source / "latest.json"
    (source / "latest.md").write_text(f"- **Generated at:** {SCAN:%Y-%m-%d %H:%M UTC}\n")
    valid = opportunity().to_dict()
    malformed = [
        None, {}, dict(valid, title=None), dict(valid, url=None),
        dict(valid, deadline_iso=None), dict(valid, deadline_iso=12345),
    ]
    raw.write_text(json.dumps(malformed + [valid]))
    public = tmp_path / "public"
    assert export(source, public, now=SCAN) == 1
    assert validate(public) == SCAN.isoformat()
    original = {path.name: path.read_bytes() for path in public.iterdir()}
    raw.write_text(json.dumps(malformed))
    with pytest.raises(ValueError, match="No publishable events"):
        export(source, public, now=SCAN)
    assert original == {path.name: path.read_bytes() for path in public.iterdir()}


def test_validate_rejects_malformed_public_row(tmp_path):
    from scout.public_report import json_feed

    public = generate(tmp_path, [opportunity()])
    (public / "latest.json").write_text(json_feed(SCAN, [None]))
    with pytest.raises(ValueError, match="Invalid public entry"):
        validate(public)
