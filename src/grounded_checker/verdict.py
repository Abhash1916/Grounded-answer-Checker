"""Transparent verdict rules for single and compound claims."""

from .claim_extractor import split_assertions
from .evidence_matcher import Match, find_evidence
from .models import Assessment, Verdict


def classify_claim(claim: str, sentences: list[str]) -> Assessment:
    """Require evidence for every assertion before assigning full support."""
    assertions = split_assertions(claim)
    matches = [find_evidence(part, sentences) for part in assertions]
    kinds = [match.kind for match in matches]
    if kinds and all(kind == "direct" for kind in kinds):
        verdict = Verdict.SUPPORTED
    elif "direct" in kinds or "partial" in kinds:
        verdict = Verdict.PARTIALLY_SUPPORTED
    else:
        verdict = Verdict.UNSUPPORTED

    # Return the most useful single reference sentence; explain each assertion.
    priority = {"direct": 3, "partial": 2, "conflict": 1, "related": 1, "none": 0}
    best: Match = max(matches, key=lambda m: (priority[m.kind], m.score),
                      default=Match(None, "none", "No assertion was found."))
    if len(matches) == 1:
        explanation = best.reason
    else:
        explanation = " ".join(f"Part {index}: {match.reason}" for index, match in enumerate(matches, 1))
    return Assessment(claim, verdict, best.evidence, explanation)
