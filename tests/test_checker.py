"""End-to-end verdict and result tests."""

from pathlib import Path

from grounded_checker.checker import check_answer
from grounded_checker.models import Verdict

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"
REFERENCE = (EXAMPLES / "reference_policy.txt").read_text(encoding="utf-8")


def test_required_examples():
    cases = {
        "supported_case.txt": Verdict.SUPPORTED,
        "unsupported_case.txt": Verdict.UNSUPPORTED,
        "partial_case.txt": Verdict.PARTIALLY_SUPPORTED,
    }
    for filename, expected in cases.items():
        answer = (EXAMPLES / filename).read_text(encoding="utf-8")
        result = check_answer(REFERENCE, answer)
        assert len(result.assessments) == 1
        assert result.assessments[0].verdict == expected
        assert result.assessments[0].evidence
        assert result.assessments[0].explanation


def test_multiple_claims_and_summary():
    result = check_answer(REFERENCE, "Customers can request a refund within 30 days of purchase. "
                          "Customers can request a refund within 60 days of purchase. "
                          "Refunds are processed to the original payment method.")
    assert [a.verdict for a in result.assessments] == [
        Verdict.SUPPORTED, Verdict.UNSUPPORTED, Verdict.SUPPORTED
    ]
    data = result.to_dict()
    assert (data["total_claims"], data["supported_claims"], data["unsupported_claims"]) == (3, 2, 1)
    assert data["partially_supported_claims"] == 0


def test_missing_evidence():
    assessment = check_answer(REFERENCE, "Employees receive free parking.").assessments[0]
    assert assessment.verdict == Verdict.UNSUPPORTED
    assert assessment.evidence is None


def test_compound_claim_can_use_separate_reference_sentences():
    answer = ("Customers can request a refund within 30 days of purchase, "
              "and refunds are processed to the original payment method.")
    assert check_answer(REFERENCE, answer).assessments[0].verdict == Verdict.SUPPORTED
