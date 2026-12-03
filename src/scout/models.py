from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass
class Opportunity:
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

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
