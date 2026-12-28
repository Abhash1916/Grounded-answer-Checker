"""Create downloadable reports from actual checker results."""

from io import BytesIO
from pathlib import Path
import re
from xml.sax.saxutils import escape

from .models import CheckResult, Verdict


def report_data(result: CheckResult) -> dict:
    """Add an overall verdict to the existing assessment data."""
    verdicts = [item.verdict for item in result.assessments]
    if verdicts and all(value == Verdict.SUPPORTED for value in verdicts):
        overall = Verdict.SUPPORTED
    elif not verdicts or all(value == Verdict.UNSUPPORTED for value in verdicts):
        overall = Verdict.UNSUPPORTED
    else:
        overall = Verdict.PARTIALLY_SUPPORTED
    return {"overall_verdict": overall, **result.to_dict()}


def pdf_report(result: CheckResult) -> bytes:
    """Render a paginated PDF using the evaluated claims and evidence."""
    import reportlab
    from reportlab.lib import colors
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import inch
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

    # ReportLab ships these redistributable fonts with the package.
    font_dir = Path(reportlab.__file__).parent / "fonts"
    if "GroundedVera" not in pdfmetrics.getRegisteredFontNames():
        pdfmetrics.registerFont(TTFont("GroundedVera", str(font_dir / "Vera.ttf")))
        pdfmetrics.registerFont(TTFont("GroundedVeraBold", str(font_dir / "VeraBd.ttf")))
    styles = getSampleStyleSheet()
    title = ParagraphStyle("ReportTitle", parent=styles["Title"], fontName="GroundedVeraBold",
                           textColor=colors.HexColor("#30266c"), spaceAfter=18)
    heading = ParagraphStyle("ReportHeading", parent=styles["Heading2"], fontName="GroundedVeraBold",
                             textColor=colors.HexColor("#30266c"), spaceBefore=12)
    body = ParagraphStyle("ReportBody", parent=styles["BodyText"], fontName="GroundedVera",
                          leading=15, spaceAfter=7, splitLongWords=True)

    def safe_text(value: str) -> str:
        clean = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", value)
        return escape(clean).replace("\n", "<br/>")

    data = report_data(result)
    story = [Paragraph("Grounded Answer Checker", title),
             Paragraph("Evaluation report", heading),
             Paragraph("Overall verdict: " + str(data["overall_verdict"]).replace("_", " "), body),
             Paragraph(f"Total claims: {data['total_claims']} | Supported: {data['supported_claims']} | "
                       f"Partially supported: {data['partially_supported_claims']} | "
                       f"Unsupported: {data['unsupported_claims']}", body)]
    for index, item in enumerate(result.assessments, 1):
        story.extend([
            Spacer(1, 0.1 * inch),
            Paragraph(f"Claim {index} — {str(item.verdict).replace('_', ' ')}", heading),
            Paragraph(safe_text(item.claim), body),
            Paragraph("Reference evidence", heading),
            Paragraph(safe_text(item.evidence or "No relevant evidence found."), body),
            Paragraph("Explanation", heading),
            Paragraph(safe_text(item.explanation), body),
        ])
    output = BytesIO()
    document = SimpleDocTemplate(output, title="Grounded Answer Checker report",
                                 leftMargin=0.8 * inch, rightMargin=0.8 * inch)

    def page_number(canvas, doc):
        canvas.setFont("GroundedVera", 9)
        canvas.drawRightString(doc.pagesize[0] - doc.rightMargin, 0.45 * inch, str(doc.page))

    document.build(story, onFirstPage=page_number, onLaterPages=page_number)
    return output.getvalue()
