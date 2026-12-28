"""Structured results shared by the checker and its interfaces."""

from dataclasses import asdict, dataclass
from enum import StrEnum


class Verdict(StrEnum):
    SUPPORTED = "SUPPORTED"
    PARTIALLY_SUPPORTED = "PARTIALLY_SUPPORTED"
    UNSUPPORTED = "UNSUPPORTED"


@dataclass(frozen=True)
class Assessment:
    claim: str
    verdict: Verdict
    evidence: str | None
    explanation: str


@dataclass(frozen=True)
class CheckResult:
    assessments: list[Assessment]

    def to_dict(self) -> dict:
        """Return a JSON-ready result with counts derived from assessments."""
        return {
            "total_claims": len(self.assessments),
            "supported_claims": sum(a.verdict == Verdict.SUPPORTED for a in self.assessments),
            "partially_supported_claims": sum(a.verdict == Verdict.PARTIALLY_SUPPORTED for a in self.assessments),
            "unsupported_claims": sum(a.verdict == Verdict.UNSUPPORTED for a in self.assessments),
            "assessments": [asdict(a) for a in self.assessments],
        }
