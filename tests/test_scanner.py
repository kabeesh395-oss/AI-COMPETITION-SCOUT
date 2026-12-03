from scout.scanner import _deadline, _fee, _make, _score


def test_project_matching_and_eligibility():
    score, matches, signals = _score("Online student AI innovation hackathon for education")
    assert "STUDY-MATE" in matches
    assert "Personal AI OS" in matches
    assert "online/remote" in signals
    assert "student" in signals
    assert score > 0


def test_fee_signal_does_not_claim_unknown_is_free():
    assert _fee("Open innovation challenge for students") == "unknown"
    assert _fee("No entry fee for participants") == "appears_free_verify_official_rules"


def test_deadline_extraction():
    assert _deadline("Registration closes December 14, 2026") == "December 14, 2026"


def test_non_competition_is_filtered():
    assert _make("Python course", "https://example.org/course", "test") is None
