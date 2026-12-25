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
from scout.verifier import (
    _apply_devpost_verification,
    _apply_unstop_verification,
    _apply_zindi_verification,
    is_deadline_passed,
    is_devpost_host,
    parse_deadline_datetime,
    verify_and_classify,
)

REF_NOW = datetime(2026, 12, 3, 6, 0, tzinfo=timezone.utc)


def test_deadline_timezone_and_expiry():
    iso_future, tz_lbl, _ = parse_deadline_datetime("Dec 22, 2026 @ 12:00pm PST")
    assert iso_future.startswith("2026-12-22T12:00:00-08:00")
    assert tz_lbl == "PST"
    assert is_deadline_passed(iso_future, now=REF_NOW) is False

    iso_past, _, _ = parse_deadline_datetime("2026-11-30T23:59:00+05:30")
    assert is_deadline_passed(iso_past, now=REF_NOW) is True

    # Ensure IST and '+05:30 (IST)' fallback_tz produce +05:30 rather than UTC
    iso_ist, tz_ist, _ = parse_deadline_datetime("2027-01-15 18:00", fallback_tz="IST")
    assert iso_ist == "2027-01-15T18:00:00+05:30"
    assert tz_ist == "IST"

    iso_ist2, _, _ = parse_deadline_datetime("2027-01-15 18:00", fallback_tz="+05:30 (IST)")
    assert iso_ist2 == "2027-01-15T18:00:00+05:30"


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


def test_partner_and_cohort_restrictions_are_not_eligible():
    partner_opp = Opportunity(
        title="AWS MSP AI Hackathon",
        url="https://aws-agentic-msp.devpost.com/",
        official_url="https://aws-agentic-msp.devpost.com/",
        source="Devpost",
        online_status="online",
    )
    _apply_devpost_verification(
        partner_opp,
        {
            "fetched": True,
            "info_text": "Deadline: Dec 11, 2026 @ 12:00pm PST",
            "elig_text": "Above legal age of majority in country of residence",
            "rules_text": (
                "NO PURCHASE OR PAYMENT NECESSARY. Open to individuals employed by or authorized to act on behalf "
                "of an organization that has registered with the AWS Partner Network (APN) and signed APN Terms."
            ),
            "combined_text": "NO PURCHASE OR PAYMENT NECESSARY",
        },
        {},
    )
    verify_and_classify(partner_opp, fetch_official=False, now=REF_NOW)
    assert partner_opp.classification == CLASSIFICATION_NOT_ELIGIBLE
    assert "Partner/employer restriction" in partner_opp.eligibility_verified

    cohort_opp = Opportunity(
        title="SPJIMR Startup Talent Hunt",
        url="https://unstop.com/competitions/spjimr-1",
        official_url="https://unstop.com/competitions/spjimr-1",
        source="Unstop",
    )
    _apply_unstop_verification(
        cohort_opp,
        {
            "fetched": True,
            "competition": {
                "paid": 0,
                "region": "online",
                "regnRequirements": {"min_team_size": 1, "max_team_size": 3, "end_regn_dt": "2027-01-31T23:59:00+05:30"},
                "filters": [{"type": "eligible", "name": "Undergraduate"}],
            },
            "details_text": "Eligible Cohorts: Class of 2027: Final-year undergraduate students. Class of 2028: Pre-final year.",
        },
        {},
    )
    verify_and_classify(cohort_opp, fetch_official=False, now=REF_NOW)
    assert cohort_opp.classification == CLASSIFICATION_NOT_ELIGIBLE
    assert "Graduation cohort restriction" in cohort_opp.eligibility_verified


def test_hybrid_paid_none_secondary_email_and_team_mismatch_downgraded():
    # Hybrid offline finale in details should not become Verified opportunity
    hybrid_opp = Opportunity(
        title="Startup Series - IIT Madras",
        url="https://unstop.com/competitions/startup-series-1",
        official_url="https://unstop.com/competitions/startup-series-1",
        source="Unstop",
    )
    _apply_unstop_verification(
        hybrid_opp,
        {
            "fetched": True,
            "competition": {
                "paid": 0,
                "region": "online",
                "regnRequirements": {"min_team_size": 1, "max_team_size": 8, "end_regn_dt": "2026-12-13T23:59:55+05:30"},
                "filters": [{"type": "eligible", "name": "Undergraduate"}],
            },
            "details_text": "Prize pool worth INR 7,00,000. Grand Finale Live Pitch Showdown at E-Summit, IIT Madras.",
        },
        {},
    )
    verify_and_classify(hybrid_opp, fetch_official=False, now=REF_NOW)
    assert hybrid_opp.online_status == "hybrid"
    assert hybrid_opp.classification == CLASSIFICATION_NEEDS_CONFIRMATION
    assert "7,00,000" in hybrid_opp.prizes

    # paid=None must stay unknown (not free_verified)
    unknown_fee = Opportunity(
        title="Unpriced Challenge",
        url="https://unstop.com/hackathons/unknown-fee-1",
        official_url="https://unstop.com/hackathons/unknown-fee-1",
        source="Unstop",
    )
    _apply_unstop_verification(
        unknown_fee,
        {
            "fetched": True,
            "competition": {
                "paid": None,
                "region": "online",
                "regnRequirements": {"min_team_size": 1, "max_team_size": 2, "end_regn_dt": "2026-12-20T23:59:00+05:30"},
                "filters": [{"type": "eligible", "name": "All"}],
            },
            "details_text": "Online AI challenge.",
        },
        {},
    )
    verify_and_classify(unknown_fee, fetch_official=False, now=REF_NOW)
    assert unknown_fee.fee_signal == "unknown"
    assert unknown_fee.classification == CLASSIFICATION_NEEDS_CONFIRMATION

    # Secondary off-platform email registration must require confirmation
    secondary_reg = Opportunity(
        title="Agentic AI Hackathon 2026",
        url="https://unstop.com/hackathons/proton-1",
        official_url="https://unstop.com/hackathons/proton-1",
        source="Unstop",
    )
    _apply_unstop_verification(
        secondary_reg,
        {
            "fetched": True,
            "competition": {
                "paid": 0,
                "region": "online",
                "regnRequirements": {"min_team_size": 1, "max_team_size": 2, "end_regn_dt": "2026-12-10T00:00:00+05:30"},
                "filters": [{"type": "eligible", "name": "All"}],
            },
            "details_text": "After the initial registration period ends, participants will receive an official email with the actual registration link.",
        },
        {},
    )
    verify_and_classify(secondary_reg, fetch_official=False, now=REF_NOW)
    assert secondary_reg.classification == CLASSIFICATION_NEEDS_CONFIRMATION


def test_zindi_rules_blocks_parsing():
    open_zindi = Opportunity(
        title="AMD Global Physical AI Behavioral Safety Challenge",
        url="https://zindi.africa/competitions/amd-1",
        official_url="https://zindi.africa/competitions/amd-1",
        source="Zindi",
    )
    _apply_zindi_verification(
        open_zindi,
        {
            "fetched": True,
            "data": {
                "end_time": "2027-02-14T23:59:00.000Z",
                "reward": "$10 000 USD",
                "allow_teams": True,
                "rules": {
                    "content": {
                        "blocks": [
                            {"text": "Languages and tools: You may only use open-source languages and tools."},
                            {"text": "Who can compete: Open to all"},
                            {"text": "Team size: Max team size of 4"},
                        ]
                    }
                },
            },
        },
    )
    verify_and_classify(open_zindi, fetch_official=False, now=REF_NOW)
    assert open_zindi.classification == CLASSIFICATION_VERIFIED
    assert open_zindi.team_requirement == "Solo allowed (1–4 members)"

    restricted_zindi = Opportunity(
        title="Regional Zindi Challenge",
        url="https://zindi.africa/competitions/sa-1",
        official_url="https://zindi.africa/competitions/sa-1",
        source="Zindi",
    )
    _apply_zindi_verification(
        restricted_zindi,
        {
            "fetched": True,
            "data": {
                "end_time": "2027-02-14T23:59:00.000Z",
                "rules": {"blocks": [{"text": "Who can compete: Open only to residents of South Africa"}]},
            },
        },
    )
    verify_and_classify(restricted_zindi, fetch_official=False, now=REF_NOW)
    assert restricted_zindi.classification == CLASSIFICATION_NOT_ELIGIBLE

    empty_zindi = Opportunity(
        title="GenAI Empty Rules Challenge",
        url="https://zindi.africa/competitions/empty-1",
        official_url="https://zindi.africa/competitions/empty-1",
        source="Zindi",
    )
    _apply_zindi_verification(
        empty_zindi,
        {"fetched": True, "data": {"end_time": "2027-02-14T23:59:00.000Z", "rules": []}},
    )
    verify_and_classify(empty_zindi, fetch_official=False, now=REF_NOW)
    assert empty_zindi.classification == CLASSIFICATION_NEEDS_CONFIRMATION

    intl_zindi = Opportunity(
        title="GenAI for Good Challenge: Cities Edition",
        url="https://zindi.africa/competitions/genai-good-1",
        official_url="https://zindi.africa/competitions/genai-good-1",
        source="Zindi",
    )
    _apply_zindi_verification(
        intl_zindi,
        {
            "fetched": True,
            "data": {
                "end_time": "2026-12-13T04:59:00.000Z",
                "rules": {
                    "content": {
                        "blocks": [
                            {
                                "text": "Who can compete: The Gen AI for Good Challenge: Cities Edition is open to legal residents of the United States and international jurisdictions where permitted by local law."
                            }
                        ]
                    }
                },
            },
        },
    )
    verify_and_classify(intl_zindi, fetch_official=False, now=REF_NOW)
    assert intl_zindi.classification == CLASSIFICATION_VERIFIED


def test_quiz_and_fresh_repo_and_public_personal_os_drafter():
    quiz = Opportunity(
        title="Gemini AI Quiz 2026",
        url="https://unstop.com/quiz/gemini-quiz-1",
        official_url="https://unstop.com/quiz/gemini-quiz-1",
        source="Unstop",
        category="AI/ML Quiz",
        fee_signal="free_verified",
        entry_fee="Free (₹0 via Unstop API)",
        deadline_signal="2026-12-31 00:00 +05:30 (IST)",
        deadline_timezone="+05:30 (IST)",
        international_accepted="yes_india",
        online_status="online",
        team_requirement="Solo only (1 member)",
        verification_status="official_rules_verified",
    )
    verify_and_classify(quiz, fetch_official=False, now=REF_NOW)
    enrich_with_application_pack(quiz)
    assert quiz.recommended_project == "N/A (Online Quiz / Assessment)"
    assert quiz.application_pack["pitch_outline"] == []
    assert "extending STUDY-MATE" not in quiz.application_pack["draft_application_answers"].get("3_competition_fit", "")

    fresh_hack = Opportunity(
        title="OfEd Agent Engineering Hackathon 2026",
        url="https://unstop.com/hackathons/ofed-1",
        official_url="https://unstop.com/hackathons/ofed-1",
        source="Unstop",
        summary="Build an agent with evals and guardrails. All build code is written between 18 Dec and 20 Dec; we check the git commit history.",
        category="Hackathon",
        fee_signal="free_verified",
        entry_fee="Free (₹0 via Unstop API)",
        deadline_signal="2026-12-16 00:00 +05:30 (IST)",
        deadline_timezone="+05:30 (IST)",
        international_accepted="yes_india",
        online_status="online",
        team_requirement="Solo allowed (1–4 members)",
        verification_status="official_rules_verified",
    )
    verify_and_classify(fresh_hack, fetch_official=False, now=REF_NOW)
    enrich_with_application_pack(fresh_hack)
    assert fresh_hack.fresh_repo_required is True
    assert "Fresh Build" in fresh_hack.recommended_project
    assert "we are extending" not in fresh_hack.application_pack["draft_application_answers"]["3_competition_fit"].lower()
    # Must NOT leak unpublished local FastAPI / KABEESH-PERSONAL-INTELLIGENCE claims into public drafts
    desc = fresh_hack.application_pack["draft_project_description"]
    assert "KABEESH-PERSONAL-INTELLIGENCE" not in desc
    assert "3-layer JSON memory" not in desc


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


def test_quiz_url_inference_and_non_matching_cad_hackathon():
    from scout.scanner import _infer_category

    assert _infer_category("Claude AI QuizOff", "https://unstop.com/quiz/claude-ai-quizoff-123") == "AI/ML Quiz"

    cad_opp = Opportunity(
        title="Zero-G Hacks — Free 72-Hour Online 3D CAD & Slicer Hackathon",
        url="https://unstop.com/hackathons/zero-g-1",
        official_url="https://unstop.com/hackathons/zero-g-1",
        source="Unstop",
        category="Research & AI/ML Challenge",
        summary="3D CAD and slicer engineering hackathon.",
        fee_signal="free_verified",
        entry_fee="Free",
        deadline_signal="2026-12-15 00:00 +05:30 (IST)",
        international_accepted="yes_india",
        online_status="online",
        verification_status="official_rules_verified",
    )
    enrich_with_application_pack(cad_opp)
    assert cad_opp.recommended_project == "New Build (No direct match among 4 repos)"


def test_devpost_host_validation_and_fetch_guard(monkeypatch):
    assert is_devpost_host("devpost.com") is True
    assert is_devpost_host("https://devpost.com/hackathons") is True
    assert is_devpost_host("https://codegeist2026.devpost.com/") is True
    assert is_devpost_host("notdevpost.com") is False
    assert is_devpost_host("https://notdevpost.com/contest") is False
    assert is_devpost_host("https://devpost.com.evil.org/") is False
    assert is_devpost_host("") is False

    called_urls: list[str] = []

    def fake_fetch_devpost(url: str):
        called_urls.append(url)
        return {"fetched": True, "combined_text": "worldwide", "rules_text": "worldwide"}

    monkeypatch.setattr("scout.verifier._fetch_devpost_details", fake_fetch_devpost)

    lookalike = Opportunity(
        title="Lookalike Contest",
        url="https://notdevpost.com/contest",
        official_url="https://notdevpost.com/contest",
        source="Other",
        category="AI Hackathon",
        summary="Lookalike host should not invoke Devpost rules parser.",
        online_status="online",
    )
    verify_and_classify(lookalike, fetch_official=True, now=REF_NOW)
    assert called_urls == []


def test_devpost_open_to_individuals_and_local_only_not_verified():
    common_info = "Deadline: Dec 22, 2026 @ 12:00pm PST"

    opp_ind = Opportunity(
        title="Individual Age Only Hackathon",
        url="https://ind.devpost.com/",
        official_url="https://ind.devpost.com/",
        source="Devpost",
        category="AI Hackathon",
        online_status="online",
    )
    _apply_devpost_verification(
        opp_ind,
        {
            "fetched": True,
            "info_text": common_info,
            "elig_text": "Open to individuals who are at least 18 years old.",
            "rules_text": "NO PURCHASE OR PAYMENT NECESSARY. Open to individuals of age of majority.",
            "combined_text": f"{common_info} NO PURCHASE OR PAYMENT NECESSARY. Open to individuals.",
        },
        {},
    )
    verify_and_classify(opp_ind, fetch_official=False, now=REF_NOW)
    assert opp_ind.deadline_iso
    assert opp_ind.international_accepted == "unknown"
    assert opp_ind.classification == CLASSIFICATION_NEEDS_CONFIRMATION
    assert "India/international eligibility" in opp_ind.eligibility_verified

    opp_ontario = Opportunity(
        title="Ontario Regional Hackathon",
        url="https://ontario.devpost.com/",
        official_url="https://ontario.devpost.com/",
        source="Devpost",
        category="AI Hackathon",
        online_status="online",
    )
    _apply_devpost_verification(
        opp_ontario,
        {
            "fetched": True,
            "info_text": common_info,
            "elig_text": "Open to individuals 18+ who are legal residents of Ontario.",
            "rules_text": "NO PURCHASE OR PAYMENT NECESSARY. Open to individuals who reside in Ontario.",
            "combined_text": f"{common_info} NO PURCHASE OR PAYMENT NECESSARY.",
        },
        {},
    )
    verify_and_classify(opp_ontario, fetch_official=False, now=REF_NOW)
    assert opp_ontario.classification != CLASSIFICATION_VERIFIED
    assert opp_ontario.classification == CLASSIFICATION_NEEDS_CONFIRMATION

    opp_us_only = Opportunity(
        title="US Only Hackathon",
        url="https://usonly.devpost.com/",
        official_url="https://usonly.devpost.com/",
        source="Devpost",
        category="AI Hackathon",
        online_status="online",
    )
    _apply_devpost_verification(
        opp_us_only,
        {
            "fetched": True,
            "info_text": common_info,
            "elig_text": "Open to US residents only.",
            "rules_text": "NO PURCHASE OR PAYMENT NECESSARY. Open to individuals in United States only.",
            "combined_text": f"{common_info} NO PURCHASE OR PAYMENT NECESSARY.",
        },
        {},
    )
    verify_and_classify(opp_us_only, fetch_official=False, now=REF_NOW)
    assert opp_us_only.classification == CLASSIFICATION_NOT_ELIGIBLE

    opp_global = Opportunity(
        title="Global Devpost Hackathon",
        url="https://global.devpost.com/",
        official_url="https://global.devpost.com/",
        source="Devpost",
        category="AI Hackathon",
        online_status="online",
    )
    _apply_devpost_verification(
        opp_global,
        {
            "fetched": True,
            "info_text": common_info,
            "elig_text": "Open to individuals 18+ across all countries/territories.",
            "rules_text": (
                "NO PURCHASE OR PAYMENT NECESSARY. "
                "IS NOT open to: Individuals who are residents of Cuba, Iran, North Korea, or Crimea."
            ),
            "combined_text": f"{common_info} NO PURCHASE OR PAYMENT NECESSARY.",
        },
        {},
    )
    verify_and_classify(opp_global, fetch_official=False, now=REF_NOW)
    assert opp_global.international_accepted == "yes"
    assert opp_global.classification == CLASSIFICATION_VERIFIED


def test_unstop_generic_tags_require_explicit_geo_evidence():
    generic_filters = [
        {"type": "eligible", "name": "All"},
        {"type": "eligible", "name": "Students"},
        {"type": "eligible", "name": "Undergraduate"},
        {"type": "eligible", "name": "Engineering Students"},
    ]

    opp_generic = Opportunity(
        title="Agentic AI Build Challenge",
        url="https://unstop.com/hackathons/agentic-ai-123",
        official_url="https://unstop.com/hackathons/agentic-ai-123",
        source="Unstop",
        category="AI Hackathon",
        summary="Build autonomous multi-agent workflows online.",
        online_status="online",
    )
    _apply_unstop_verification(
        opp_generic,
        {
            "fetched": True,
            "competition": {
                "paid": 0,
                "region": "online",
                "regnRequirements": {
                    "end_regn_dt": "2026-12-20 23:59:00",
                    "min_team_size": 1,
                    "max_team_size": 3,
                },
                "filters": generic_filters,
            },
            "details_text": "Open to individuals and small teams. Build a working prototype.",
        },
        {},
    )
    verify_and_classify(opp_generic, fetch_official=False, now=REF_NOW)
    assert opp_generic.international_accepted == "unknown"
    assert opp_generic.classification == CLASSIFICATION_NEEDS_CONFIRMATION

    opp_india = Opportunity(
        title="India AI Challenge",
        url="https://unstop.com/hackathons/india-ai-456",
        official_url="https://unstop.com/hackathons/india-ai-456",
        source="Unstop",
        category="AI Hackathon",
        summary="Online AI challenge.",
        online_status="online",
    )
    _apply_unstop_verification(
        opp_india,
        {
            "fetched": True,
            "competition": {
                "paid": 0,
                "region": "online",
                "regnRequirements": {
                    "end_regn_dt": "2026-12-20 23:59:00",
                    "min_team_size": 1,
                    "max_team_size": 3,
                },
                "filters": generic_filters,
            },
            "details_text": "National hackathon open to undergraduate students across India.",
        },
        {},
    )
    verify_and_classify(opp_india, fetch_official=False, now=REF_NOW)
    assert opp_india.international_accepted == "yes_india"
    assert opp_india.classification == CLASSIFICATION_VERIFIED


def test_write_reports_creates_buckets_history_diff_and_tracker(tmp_path):
    from pathlib import Path

    v_item = Opportunity(
        title="OfEd Agent Engineering Hackathon 2026: Data, Evals & Optimisation",
        url="https://unstop.com/hackathons/ofed-agent-engineering-hackathon-2026-data-evals-optimisation-build-and-measure-ai-agents-ofpeople-foundation-1840412",
        official_url="https://unstop.com/hackathons/ofed-agent-engineering-hackathon-2026-data-evals-optimisation-build-and-measure-ai-agents-ofpeople-foundation-1840412",
        source="Unstop Public Opportunities",
        classification=CLASSIFICATION_VERIFIED,
        eligibility_verified="Verified",
        deadline_iso="2026-12-16T00:00:00+05:30",
    )
    expired_item = Opportunity(
        title="Expired Hackathon",
        url="https://example.org/expired",
        official_url="https://example.org/expired",
        source="Devpost",
        classification=CLASSIFICATION_DEADLINE_PASSED,
        eligibility_verified="Deadline passed",
    )
    unknown_item = Opportunity(
        title="Unclear Residency Contest",
        url="https://example.org/unclear",
        official_url="https://example.org/unclear",
        source="Unstop",
        classification=CLASSIFICATION_NEEDS_CONFIRMATION,
        eligibility_verified="Needs confirmation",
    )
    suspicious_item = Opportunity(
        title="News Lead",
        url="https://news.google.com/rss/articles/123",
        official_url="https://news.google.com/rss/articles/123",
        source="Google News",
        classification=CLASSIFICATION_SUSPICIOUS,
        eligibility_verified="Unverified",
    )

    tracked_file = Path(tmp_path) / "tracked.json"
    tracked_file.write_text(
        json.dumps(
            [
                {
                    "id": "ofed",
                    "title": "OfEd Agent Engineering Hackathon 2026",
                    "url": "https://unstop.com/hackathons/ofed-agent-engineering-hackathon-2026-data-evals-optimisation-build-and-measure-ai-agents-ofpeople-foundation-1840412/?utm_source=test",
                    "priority": "P1",
                    "status": "prepping_offline",
                    "deadline_iso": "2026-12-16T00:00:00+05:30",
                    "deadline_label": "2026-12-16 00:00 IST",
                    "repo_policy": "fresh_repo_required",
                    "recommended_project": "Fresh Build",
                    "required_work": "Prepare 1-page idea + 20-case eval spec.",
                    "next_action": "Confirm faculty mentor.",
                }
            ]
        ),
        encoding="utf-8",
    )

    day1 = datetime(2026, 12, 2, 8, 0, tzinfo=timezone.utc)
    day2 = datetime(2026, 12, 3, 8, 0, tzinfo=timezone.utc)

    write_reports(
        [expired_item, suspicious_item],
        out_dir=tmp_path,
        scan_stats={"raw_discovered": 3, "duplicates_removed_total": 1, "duplicates": [{"reason": "canonical_url"}]},
        tracked_path=tracked_file,
        scan_date=day1,
    )
    md_path, _ = write_reports(
        [v_item, unknown_item, suspicious_item],
        out_dir=tmp_path,
        scan_stats={"raw_discovered": 4, "duplicates_removed_total": 1, "duplicates": [{"reason": "normalized_title"}]},
        tracked_path=tracked_file,
        scan_date=day2,
    )

    buckets_dir = tmp_path / "buckets"
    assert json.loads((buckets_dir / "verified.json").read_text(encoding="utf-8"))[0]["title"].startswith("OfEd")
    assert len(json.loads((buckets_dir / "needs_confirmation.json").read_text(encoding="utf-8"))) == 1
    assert len(json.loads((buckets_dir / "suspicious_unverified.json").read_text(encoding="utf-8"))) == 1
    assert json.loads((buckets_dir / "duplicates.json").read_text(encoding="utf-8"))[0]["reason"] == "normalized_title"

    history_day2 = json.loads((tmp_path / "history" / "2026-12-03.json").read_text(encoding="utf-8"))
    assert history_day2["diff_vs_previous"]["previous_snapshot"] == "2026-12-02.json"
    assert len(history_day2["diff_vs_previous"]["newly_verified"]) == 1
    assert len(history_day2["diff_vs_previous"]["new_opportunities"]) == 2

    tracker_md = (tmp_path / "tracker.md").read_text(encoding="utf-8")
    assert "OfEd Agent Engineering Hackathon 2026" in tracker_md
    assert "Verified opportunity" in tracker_md
    assert "12d left" in tracker_md
    assert "Scan History Diff (vs `2026-12-02.json`)" in md_path.read_text(encoding="utf-8")


def test_repo_tracked_competitions_config_is_valid():
    from scout.report import DEFAULT_TRACKED_PATH, load_tracked_competitions

    rows = load_tracked_competitions(DEFAULT_TRACKED_PATH)
    assert len(rows) >= 5
    for row in rows:
        assert row["id"]
        assert row["url"].startswith("https://")
        assert row["deadline_iso"]
        assert row["repo_policy"]
        assert row["next_action"]


def test_unconfirmed_cost_and_deadline_cannot_be_promoted():
    for signal, fee in (
        ("registration opening soon", "free_verified"),
        ("2027-01-15", "free_verified"),
        ("2027-01-15T12:30:00Z", "appears_free_verify_official_rules"),
    ):
        item = Opportunity(
            title="Fixture", url="https://example.org/event", source="test",
            verification_status="official_rules_verified", online_status="online",
            international_accepted="yes", fee_signal=fee, deadline_signal=signal,
        )
        result = verify_and_classify(item, fetch_official=False, now=REF_NOW)
        assert result.classification == CLASSIFICATION_NEEDS_CONFIRMATION


def test_tracker_uses_live_deadline_for_both_label_and_countdown(tmp_path):
    from scout.report import write_tracker_report

    url = "https://example.org/event"
    tracked = tmp_path / "tracked.json"
    tracked.write_text(json.dumps([{
        "url": url, "deadline_iso": "2026-11-01T10:00:00Z", "deadline_label": "stale",
    }]), encoding="utf-8")
    item = Opportunity(title="Fixture", url=url, source="test", deadline_iso="2027-01-10T10:00:00Z")
    path, rows = write_tracker_report([item], tmp_path, tracked, REF_NOW)
    assert rows[0]["deadline_source"] == "live_scan"
    assert rows[0]["deadline_label"] == item.deadline_iso
    assert "stale" not in path.read_text(encoding="utf-8")
