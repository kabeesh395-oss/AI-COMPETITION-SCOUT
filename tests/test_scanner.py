from types import SimpleNamespace
from unittest.mock import MagicMock

from scout.browser_inspect import _safe_meta_description
from scout.scanner import _deadline, _fee, _make, _score, canonicalize_url, collect, collect_with_stats, scan_rss


def test_project_matching_and_eligibility():
    score, matches, signals = _score("Online student AI innovation hackathon for education")
    assert "STUDY-MATE" in matches
    assert "Personal AI OS" in matches
    assert "online/remote" in signals
    assert "student" in signals
    assert score > 0


def test_no_substring_false_positives_for_ai_or_studymate():
    score, matches, _ = _score("AIA architecture sustainability training detail challenge")
    assert "Personal AI OS" not in matches
    assert "STUDY-MATE" not in matches
    assert score == 0

    _, gaming_matches, _ = _score("Students build AI for online gaming safety hackathon")
    assert "Personal AI OS" in gaming_matches
    assert "STUDY-MATE" not in gaming_matches

    # Non-AI 3D CAD / Energy / HealthTech startup events must not falsely match Personal AI OS or STUDY-MATE
    _, cad_matches, _ = _score("Zero-G Hacks — Free 72-Hour Online 3D CAD & Slicer Hackathon")
    assert cad_matches == []

    _, summit_matches, _ = _score("Ignite Summit 2027: HealthTech, B2B SaaS, FinTech for students")
    assert "STUDY-MATE" not in summit_matches
    assert "Personal AI OS" not in summit_matches

    # "Machine Learning" must not falsely match STUDY-MATE's "learning" term
    _, ml_matches, _ = _score("Kiroween 2026 Themes: Machine Learning/AI, Open Ended")
    assert "STUDY-MATE" not in ml_matches
    assert "Personal AI OS" in ml_matches

    _, study_matches, _ = _score("Personalized learning assistant hackathon")
    assert "STUDY-MATE" in study_matches


def test_fee_signal_does_not_claim_unknown_is_free():
    assert _fee("Open innovation challenge for students") == "unknown"
    assert _fee("No entry fee for participants") == "appears_free_verify_official_rules"
    assert _fee("Registration fee: ₹500 per team") == "fee_mentioned_check_amount"


def test_deadline_extraction():
    assert _deadline("Registration closes December 14, 2026") == "December 14, 2026"
    assert _deadline("Deadline: Dec 22, 2026 @ 12:00pm PST") == "Dec 22, 2026 @ 12:00pm PST"
    assert _deadline("Submit by 15 Jan 2027 IST") == "15 Jan 2027 IST"
    assert _deadline("Applications close 2027-01-10") == "2027-01-10"


def test_non_competition_and_recap_news_are_filtered():
    assert _make("Python course", "https://example.org/course", "test") is None
    assert _make("University student wins global AI hackathon", "https://example.org/news", "Google News") is None
    assert _make("Register to watch students pitch startups", "https://example.org/watch", "Google News") is None


def test_canonicalize_url_preserves_ids_and_strips_tracking():
    a = canonicalize_url("https://www.Example.org/contest?id=10&utm_source=news&oc=5")
    b = canonicalize_url("https://example.org/contest/?id=10")
    c = canonicalize_url("https://example.org/contest?id=20")
    assert a == b
    assert a != c


def test_collect_deduplicates_across_sources_and_ranks_verified(monkeypatch):
    rss_item = _make(
        "Global Student AI Challenge 2027",
        "https://news.google.com/rss/articles/abc?oc=5",
        "Google News - test",
        "Online student AI challenge",
    )
    assert rss_item is not None
    platform_item = _make(
        "Global Student AI Challenge 2027",
        "https://globalai.devpost.com/",
        "Devpost Public Online Hackathons",
        "Online AI innovation challenge. No entry fee. Open worldwide above legal age of majority. Deadline: Jan 20, 2027 @ 5:00pm UTC.",
    )
    assert platform_item is not None
    platform_item.verification_status = "official_rules_verified"
    platform_item.fee_signal = "free_verified"
    platform_item.entry_fee = "Free (verified)"
    platform_item.international_accepted = "yes"
    platform_item.online_status = "online"

    monkeypatch.setattr("scout.scanner.scan_platforms", lambda: [(platform_item, {})])
    monkeypatch.setattr("scout.scanner._scan_html_with_meta", lambda: [])
    monkeypatch.setattr("scout.scanner._scan_rss_with_meta", lambda: [(rss_item, {})])

    results = collect(verify_official=False)
    assert len(results) == 1
    assert results[0].official_url == "https://globalai.devpost.com/"
    assert results[0].classification == "Verified opportunity"


def test_safe_meta_description_handles_missing_tag():
    page_missing = SimpleNamespace(locator=lambda _sel: SimpleNamespace(count=lambda: 0))
    assert _safe_meta_description(page_missing) == ""

    first_mock = MagicMock()
    first_mock.get_attribute.return_value = "Official rules page"
    page_present = SimpleNamespace(locator=lambda _sel: SimpleNamespace(count=lambda: 2, first=first_mock))
    assert _safe_meta_description(page_present) == "Official rules page"


def test_scan_rss_uses_requests_and_parses_feed(monkeypatch):
    rss_xml = b"""<?xml version="1.0" encoding="UTF-8" ?>
    <rss version="2.0"><channel><title>Test</title>
    <item>
      <title>Open Student AI Innovation Challenge 2027</title>
      <link>https://example.org/ai-challenge</link>
      <description>Online challenge for Indian students. No entry fee. Register by Jan 25, 2027.</description>
    </item>
    </channel></rss>"""

    mock_resp = MagicMock()
    mock_resp.content = rss_xml
    mock_resp.raise_for_status.return_value = None

    monkeypatch.setattr("scout.scanner.load_sources", lambda: {"rss": [{"name": "Test RSS", "url": "https://example.org/rss"}]})
    monkeypatch.setattr("scout.scanner.requests.get", lambda *a, **kw: mock_resp)

    items = scan_rss()
    assert len(items) == 1
    assert items[0].deadline_signal == "Jan 25, 2027"
    assert items[0].fee_signal == "appears_free_verify_official_rules"


def test_collect_with_stats_records_url_and_title_duplicates(monkeypatch):
    url_dup_1 = _make(
        "Open AI Challenge 2027",
        "https://example.org/open-ai?utm_source=feed",
        "Platform A",
        "Online student AI hackathon.",
    )
    url_dup_2 = _make(
        "Open AI Challenge 2027",
        "https://www.example.org/open-ai/",
        "Platform A Mirror",
        "Online student AI hackathon.",
    )
    title_dup_rss = _make(
        "Open AI Challenge 2027",
        "https://news.google.com/rss/articles/xyz",
        "Google News",
        "News lead for Open AI Challenge 2027.",
    )
    assert url_dup_1 and url_dup_2 and title_dup_rss
    url_dup_1.verification_status = "platform_listing"
    url_dup_2.verification_status = "platform_listing"

    monkeypatch.setattr("scout.scanner.scan_platforms", lambda: [(url_dup_1, {}), (url_dup_2, {})])
    monkeypatch.setattr("scout.scanner._scan_html_with_meta", lambda: [])
    monkeypatch.setattr("scout.scanner._scan_rss_with_meta", lambda: [(title_dup_rss, {})])

    results, stats = collect_with_stats(verify_official=False)
    assert len(results) == 1
    assert stats["raw_discovered"] == 3
    assert stats["duplicates_removed_by_url"] == 1
    assert stats["duplicates_removed_by_title"] == 1
    assert stats["duplicates_removed_total"] == 2
    assert len(stats["duplicates"]) == 2
    assert {d["reason"] for d in stats["duplicates"]} == {"canonical_url", "normalized_title"}
