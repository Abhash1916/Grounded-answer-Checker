"""Check factual alignment, values and polarity."""

from grounded_checker.checker import check_answer
from grounded_checker.evidence_matcher import compare_sentence, find_evidence
from grounded_checker.models import Verdict


def test_rank_direct_evidence_over_similar_sentence():
    claim = "Refunds are processed to the original payment method."
    match = find_evidence(claim, [
        "Refunds are processed to a different payment method.", claim
    ])
    assert match.evidence == claim
    assert match.kind == "direct"


def test_similar_words_different_roles_are_not_support():
    reference = "Customers pay merchants."
    assessment = check_answer(reference, "Merchants pay customers.").assessments[0]
    assert assessment.verdict == Verdict.UNSUPPORTED


def test_negation_and_contractions():
    reference = "Customers cannot request a refund."
    assert check_answer(reference, "Customers can request a refund.").assessments[0].verdict == Verdict.UNSUPPORTED
    assert check_answer("Refunds are not allowed.", "Refunds aren't allowed.").assessments[0].verdict == Verdict.SUPPORTED
    assert compare_sentence("Refunds are allowed.", "Refunds are not allowed.").kind == "conflict"


def test_changed_values_are_not_supported():
    pairs = [
        ("The fee is $25.", "The fee is $50."),
        ("The discount is 10%.", "The discount is 15%."),
        ("Applications close on 2025-06-01.", "Applications close on 2025-07-01."),
        ("Refunds arrive within 5 business days.", "Refunds arrive within 5 calendar days."),
    ]
    for reference, answer in pairs:
        assert check_answer(reference, answer).assessments[0].verdict == Verdict.UNSUPPORTED


def test_extra_detail_is_partial():
    reference = "Refunds are processed to the original payment method."
    answer = "Refunds are processed to the original payment method within 5 days."
    assert check_answer(reference, answer).assessments[0].verdict == Verdict.PARTIALLY_SUPPORTED


def test_qualifiers_do_not_create_support():
    reference = "Customers can request a refund only within 30 days."
    answer = "Customers can request a refund within 30 days."
    assert check_answer(reference, answer).assessments[0].verdict == Verdict.UNSUPPORTED


def test_conflicting_reference_is_not_full_support():
    reference = "Customers can request refunds within 30 days. Customers can request refunds within 60 days."
    assessment = check_answer(reference, "Customers can request refunds within 30 days.").assessments[0]
    assert assessment.verdict == Verdict.UNSUPPORTED
    assert "conflict" in assessment.explanation


def test_reference_compound_clauses_keep_original_evidence():
    reference = "Customers pay merchants, and merchants issue receipts."
    assessment = check_answer(reference, "Merchants issue receipts.").assessments[0]
    assert assessment.verdict == Verdict.SUPPORTED
    assert assessment.evidence == reference


def test_scoped_reference_cannot_be_detached():
    reference = "If approved, customers receive refunds and merchants issue receipts."
    assessment = check_answer(reference, "Merchants issue receipts.").assessments[0]
    assert assessment.verdict == Verdict.UNSUPPORTED


def test_currency_spacing_and_tense():
    assert compare_sentence("The fee is $ 25.", "The fee is $25.").kind == "direct"
    assert compare_sentence("Refunds are allowed.", "Refunds were allowed.").kind != "direct"


def test_signed_amounts_and_comparisons_are_distinct():
    assert compare_sentence("The balance is -$25.", "The balance is $25.").kind != "direct"
    assert compare_sentence("The balance is $-25.", "The balance is $25.").kind != "direct"
    assert compare_sentence("The balance is < $25.", "The balance is > $25.").kind != "direct"
