import json
from datetime import datetime, timezone

from scout.drafter import enrich_with_application_pack
from scout.models import (
    CLASSIFICATION_DEADLINE_PASSED,
    CLASSIFICATION_NEEDS_CONFIRMATION,
    CLASSIFICATION_NOT_ELIGIBLE,
    CLASSIFICATION_SUSPICIOUS,
    CLASSIFICATION_VERIFIED,
    Opportunity,
)
from scout.report import write_reports
from scout.verifier import is_deadline_passed, parse_deadline_datetime, verify_and_classify

REF_NOW = datetime(2026, 12, 3, 6, 0, tzinfo=timezone.utc)


def test_deadline_timezone_and_expiry():
    iso_future, tz_lbl, _ = parse_deadline_datetime("Dec 22, 2026 @ 12:00pm PST")
    assert iso_future.startswith("2026-12-22T12:00:00-08:00")
    assert tz_lbl == "PST"
    assert is_deadline_passed(iso_future, now=REF_NOW) is False

    iso_past, _, _ = parse_deadline_datetime("2026-11-30T23:59:00+05:30")
    assert is_deadline_passed(iso_past, now=REF_NOW) is True


def test_five_classifications():
    verified = Opportunity(
        title="Global EdTech AI Hackathon",
        url="https://edtech.devpost.com/",
        official_url="https://edtech.devpost.com/",
        source="Devpost",
        summary="Build AI learning apps for students. Open worldwide, 18+.",
        fee_signal="free_verified",
        entry_fee="Free (verified)",
        deadline_signal="Dec 22, 2026 @ 12:00pm PST",
        deadline_timezone="PST",
        international_accepted="yes",
        online_status="online",
        team_requirement="Solo allowed (1-4)",
        verification_status="official_rules_verified",
    )
    assert verify_and_classify(verified, fetch_official=False, now=REF_NOW).classification == CLASSIFICATION_VERIFIED

    needs_conf = Opportunity(
        title="AI Innovation Challenge",
        url="https://example.org/ai-challenge",
        official_url="https://example.org/ai-challenge",
        source="DrivenData",
        summary="Open AI competition.",
        online_status="online",
        verification_status="platform_listing",
    )
    assert verify_and_classify(needs_conf, fetch_official=False, now=REF_NOW).classification == CLASSIFICATION_NEEDS_CONFIRMATION

    paid = Opportunity(
        title="Paid Startup Pitch",
        url="https://unstop.com/competitions/paid-123",
        official_url="https://unstop.com/competitions/paid-123",
        source="Unstop",
        fee_signal="fee_mentioned_check_amount",
        entry_fee="Paid registration",
        verification_status="platform_listing",
    )
    assert verify_and_classify(paid, fetch_official=False, now=REF_NOW).classification == CLASSIFICATION_NOT_ELIGIBLE

    us_only = Opportunity(
        title="US Student AI Challenge",
        url="https://example.org/us",
        official_url="https://example.org/us",
        source="Devpost",
        summary="Open only to legal residents of the United States.",
        fee_signal="free_verified",
        entry_fee="Free",
        deadline_signal="2027-01-15",
        verification_status="official_rules_verified",
    )
    assert verify_and_classify(us_only, fetch_official=False, now=REF_NOW).classification == CLASSIFICATION_NOT_ELIGIBLE

    expired = Opportunity(
        title="November AI Contest",
        url="https://example.org/old",
        official_url="https://example.org/old",
        source="Zindi",
        deadline_signal="2026-11-20T23:59:00Z",
        verification_status="official_rules_verified",
    )
    assert verify_and_classify(expired, fetch_official=False, now=REF_NOW).classification == CLASSIFICATION_DEADLINE_PASSED

    rss_lead = Opportunity(
        title="Student Innovation Competition Lead",
        url="https://news.google.com/rss/articles/xyz",
        official_url="https://news.google.com/rss/articles/xyz",
        source="Google News - student innovation",
        verification_status="unverified",
    )
    assert verify_and_classify(rss_lead, fetch_official=False, now=REF_NOW).classification == CLASSIFICATION_SUSPICIOUS


def test_drafter_grounded_in_verified_project_evidence(tmp_path):
    opp = Opportunity(
        title="Future of Work & Career AI Hackathon",
        url="https://career-hack.devpost.com/",
        official_url="https://career-hack.devpost.com/",
        source="Devpost",
        category="CareerTech",
        summary="Build employability, resume, and interview tools for students.",
        project_matches=["Career Hub"],
        fee_signal="free_verified",
        entry_fee="Free (verified)",
        deadline_signal="Jan 15, 2027 @ 5:00pm UTC",
        deadline_timezone="UTC",
        international_accepted="yes",
        online_status="online",
        team_requirement="Solo allowed",
        deliverables=["Public code repository (GitHub/Git)", "Demo video walkthrough"],
        terms_and_ip="Entrant retains IP ownership",
        verification_status="official_rules_verified",
    )
    verify_and_classify(opp, fetch_official=False, now=REF_NOW)
    enrich_with_application_pack(opp)

    assert opp.recommended_project == "Career Hub"
    pack = opp.application_pack
    for key in (
        "official_registration_link",
        "verified_eligibility",
        "deadline_with_timezone",
        "entry_fee",
        "project_recommendation",
        "required_improvements",
        "draft_project_description",
        "draft_application_answers",
        "pitch_outline",
        "submission_checklist",
    ):
        assert key in pack and pack[key]
    assert any("Snapdragon" in gap for gap in opp.required_improvements)

    md_path, json_path = write_reports([opp], out_dir=tmp_path)
    data = json.loads(json_path.read_text(encoding="utf-8"))
    assert len(data) == 1
    assert data[0]["classification"] == CLASSIFICATION_VERIFIED
    md_text = md_path.read_text(encoding="utf-8")
    assert "Verified Opportunities" in md_text
    assert "Draft project description" in md_text
    assert "Submission checklist" in md_text


def test_in_person_india_and_quiz_scoring():
    from scout.scanner import _score

    in_person_india = Opportunity(
        title="Coimbatore Campus Robotics Hackathon",
        url="https://unstop.com/hackathons/campus-1",
        official_url="https://unstop.com/hackathons/campus-1",
        source="Unstop",
        eligibility_signals=["India", "student"],
        fee_signal="free_verified",
        entry_fee="Free",
        online_status="in_person",
        deadline_signal="2027-01-15",
        verification_status="official_rules_verified",
    )
    res = verify_and_classify(in_person_india, fetch_official=False, now=REF_NOW)
    assert res.classification == CLASSIFICATION_NOT_ELIGIBLE
    assert "In-person event in India" in res.eligibility_verified

    quiz_score, _, _ = _score("Online student AI quiz with free entry")
    hack_score, _, _ = _score("Online student AI hackathon with free entry")
    assert hack_score > quiz_score
