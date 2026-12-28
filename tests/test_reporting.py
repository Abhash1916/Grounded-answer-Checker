"""Verify report contents and overall verdicts against real evaluations."""

from io import BytesIO
import json

from pypdf import PdfReader

from grounded_checker.checker import check_answer
from grounded_checker.reporting import pdf_report, report_data


def test_overall_verdicts():
    reference = "Refunds are allowed."
    assert report_data(check_answer(reference, reference))["overall_verdict"] == "SUPPORTED"
    assert report_data(check_answer(reference, "Refunds are not allowed."))["overall_verdict"] == "UNSUPPORTED"
    mixed = check_answer(reference, "Refunds are allowed. Refunds are not allowed.")
    assert report_data(mixed)["overall_verdict"] == "PARTIALLY_SUPPORTED"


def test_pdf_and_json_contain_actual_claims_and_evidence():
    reference = "The fee is $25. Refunds are allowed."
    result = check_answer(reference, "The fee is $50. Refunds are allowed.")
    data = json.loads(json.dumps(report_data(result)))
    assert data["overall_verdict"] == "PARTIALLY_SUPPORTED"
    assert data["assessments"][0]["claim"] == "The fee is $50."
    assert data["assessments"][0]["evidence"] == "The fee is $25."
    pdf = PdfReader(BytesIO(pdf_report(result)))
    text = "\n".join(page.extract_text() for page in pdf.pages)
    for phrase in ("PARTIALLY SUPPORTED", "The fee is $50.", "The fee is $25.",
                   "Refunds are allowed.", result.assessments[0].explanation):
        assert phrase in text


def test_pdf_escapes_document_markup():
    result = check_answer("The rate is < 5%.", "The rate is < 5%.")
    text = PdfReader(BytesIO(pdf_report(result))).pages[0].extract_text()
    assert "The rate is < 5%." in text
