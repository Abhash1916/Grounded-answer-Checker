"""Coordinate claim extraction, evidence matching and result aggregation."""

from .claim_extractor import extract_claims
from .models import CheckResult
from .verdict import classify_claim


def check_answer(reference: str, answer: str) -> CheckResult:
    """Assess each answer sentence against the reference document."""
    if not reference.strip():
        raise ValueError("Reference text must not be empty.")
    if not answer.strip():
        raise ValueError("Answer text must not be empty.")
    sentences = extract_claims(reference)
    claims = extract_claims(answer)
    if not sentences or not claims:
        raise ValueError("Reference and answer must contain text with letters or numbers.")
    return CheckResult([classify_claim(claim, sentences) for claim in claims])
