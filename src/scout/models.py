from dataclasses import asdict, dataclass, field
from typing import Any

CLASSIFICATION_VERIFIED = "Verified opportunity"
CLASSIFICATION_NEEDS_CONFIRMATION = "Needs eligibility confirmation"
CLASSIFICATION_NOT_ELIGIBLE = "Not eligible"
CLASSIFICATION_DEADLINE_PASSED = "Deadline passed"
CLASSIFICATION_SUSPICIOUS = "Suspicious/unverified"

VALID_CLASSIFICATIONS = (
    CLASSIFICATION_VERIFIED,
    CLASSIFICATION_NEEDS_CONFIRMATION,
    CLASSIFICATION_NOT_ELIGIBLE,
    CLASSIFICATION_DEADLINE_PASSED,
    CLASSIFICATION_SUSPICIOUS,
)


@dataclass
class Opportunity:
    """Normalized competition lead, verification assessment, and draft pack."""

    title: str
    url: str
    source: str
    summary: str = ""
    published: str = ""
    discovered_at: str = ""
    score: int = 0
    project_matches: list[str] = field(default_factory=list)
    eligibility_signals: list[str] = field(default_factory=list)
    fee_signal: str = "unknown"
    deadline_signal: str = "unknown"
    verification_status: str = "unverified"
    notes: list[str] = field(default_factory=list)

    # Enriched discovery, eligibility, and application-prep fields
    official_url: str = ""
    organizer: str = ""
    category: str = ""
    classification: str = CLASSIFICATION_SUSPICIOUS
    eligibility_verified: str = "Unknown — verify official rules"
    eligibility_reasons: list[str] = field(default_factory=list)
    international_accepted: str = "unknown"
    online_status: str = "unknown"
    team_requirement: str = "unknown"
    deadline_iso: str = ""
    deadline_timezone: str = ""
    entry_fee: str = "unknown"
    prizes: str = ""
    deliverables: list[str] = field(default_factory=list)
    terms_and_ip: str = ""
    fresh_repo_required: bool = False
    recommended_project: str = ""
    project_reasoning: str = ""
    required_improvements: list[str] = field(default_factory=list)
    application_pack: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
