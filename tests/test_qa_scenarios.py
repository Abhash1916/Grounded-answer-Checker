"""Customer-support acceptance scenarios with independently specified verdicts."""

from dataclasses import dataclass

import pytest

from grounded_checker.checker import check_answer
from grounded_checker.models import Verdict

S = Verdict.SUPPORTED
P = Verdict.PARTIALLY_SUPPORTED
U = Verdict.UNSUPPORTED
POLICY = (
    "Customers can request a refund within 30 days of purchase. "
    "Refunds are processed to the original payment method. "
    "Digital subscriptions are non-refundable after the first 7 days."
)


@dataclass(frozen=True)
class Scenario:
    name: str
    reference: str
    answer: str
    expected: tuple[Verdict, ...] | None


SCENARIOS = [
    Scenario("supported", POLICY, "Customers can request a refund within 30 days of purchase.", (S,)),
    Scenario("fabricated", POLICY, "Customers receive free airline tickets.", (U,)),
    Scenario("partial", POLICY, "Customers can request a refund within 30 days, and every refund is processed within 5 business days.", (P,)),
    Scenario("refund-period", POLICY, "Customers can request a refund within 60 days of purchase.", (U,)),
    Scenario("amount", "The cancellation fee is $25.", "The cancellation fee is $50.", (U,)),
    Scenario("percentage", "The discount is 10%.", "The discount is 15%.", (U,)),
    Scenario("contradiction", "Refunds are not allowed.", "Refunds are allowed.", (U,)),
    Scenario("negation", "Customers cannot request a refund.", "Customers can request a refund.", (U,)),
    Scenario("missing", POLICY, "Customers receive free parking.", (U,)),
    Scenario("invented-condition", "Refunds are processed to the original payment method.",
             "Refunds are processed to the original payment method only after approval.", (P,)),
    Scenario("multiple", POLICY, "Customers can request a refund within 30 days of purchase. "
             "Customers can request a refund within 60 days of purchase.", (S, U)),
    Scenario("reversed-roles", "Customers pay merchants.", "Merchants pay customers.", (U,)),
    Scenario("empty-reference", "  ", "Refunds are allowed.", None),
    Scenario("long-reference", " ".join(f"Product {i} ships within 3 days." for i in range(1000)),
             "Product 99 ships within 3 days.", (S,)),
    Scenario("ambiguous", "Refunds may be available.", "Refunds are available.", (U,)),
    Scenario("date", "Applications close on 2025-06-01.", "Applications close on 2025-07-01.", (U,)),
    Scenario("business-days", "Refunds arrive within 5 business days.", "Refunds arrive within 5 calendar days.", (U,)),
    Scenario("paraphrase", "Customers are permitted to request refunds.", "Customers can request refunds.", (S,)),
    Scenario("different-product", "Product 12 ships within 3 days.", "Product 13 ships within 3 days.", (U,)),
    Scenario("grade", "Grade A is eligible.", "Grade is eligible.", (U,)),
    Scenario("unicode-location", "Refunds are available in 日本.", "Refunds are available in 中国.", (U,)),
    Scenario("unicode-match", "Le café est gratuit.", "Le café est gratuit.", (S,)),
    Scenario("spanish-negation", "Los reembolsos no son posibles.", "Los reembolsos son posibles.", (U,)),
    Scenario("conflicting-policy", "Refunds are allowed. Refunds are not allowed.", "Refunds are allowed.", (U,)),
    Scenario("different-deadline", "Refunds arrive within 5 days.", "Refunds arrive within 8 days.", (U,)),
    Scenario("extra-deadline", "Refunds are processed to the original payment method.",
             "Refunds are processed to the original payment method within 5 days.", (P,)),
    Scenario("empty-answer", POLICY, "\n ", None),
]


@pytest.mark.parametrize("scenario", SCENARIOS, ids=lambda scenario: scenario.name)
def test_customer_scenario(scenario: Scenario) -> None:
    if scenario.expected is None:
        with pytest.raises(ValueError):
            check_answer(scenario.reference, scenario.answer)
        return
    result = check_answer(scenario.reference, scenario.answer)
    assert tuple(item.verdict for item in result.assessments) == scenario.expected
    for item in result.assessments:
        assert item.explanation
        assert item.evidence is None or item.evidence in scenario.reference
