"""Exercise real, in-memory documents in each supported format."""

from io import BytesIO
from zipfile import ZipFile

from docx import Document
from pptx import Presentation
from pptx.util import Inches
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject
import pytest

from grounded_checker.document_import import extract_document, MAX_FILE_BYTES


def pdf_with_text() -> bytes:
    writer = PdfWriter()
    page = writer.add_blank_page(width=300, height=200)
    font = DictionaryObject({NameObject("/Type"): NameObject("/Font"),
                             NameObject("/Subtype"): NameObject("/Type1"),
                             NameObject("/BaseFont"): NameObject("/Helvetica")})
    page[NameObject("/Resources")] = DictionaryObject({
        NameObject("/Font"): DictionaryObject({NameObject("/F1"): writer._add_object(font)})
    })
    stream = DecodedStreamObject()
    stream.set_data(b"BT /F1 12 Tf 20 100 Td (Refunds are allowed.) Tj ET")
    page[NameObject("/Contents")] = writer._add_object(stream)
    output = BytesIO()
    writer.write(output)
    return output.getvalue()


def test_pdf():
    assert "Refunds are allowed." in extract_document(pdf_with_text(), "policy.pdf")


def test_docx():
    document = Document()
    document.add_paragraph("Refunds are allowed.")
    document.add_table(rows=1, cols=2).cell(0, 0).text = "30 days"
    output = BytesIO()
    document.save(output)
    text = extract_document(output.getvalue(), "policy.docx")
    assert "Refunds are allowed." in text and "30 days" in text


def test_pptx():
    presentation = Presentation()
    slide = presentation.slides.add_slide(presentation.slide_layouts[6])
    slide.shapes.add_textbox(Inches(1), Inches(1), Inches(4), Inches(1)).text = "Refunds are allowed."
    output = BytesIO()
    presentation.save(output)
    assert "Refunds are allowed." in extract_document(output.getvalue(), "policy.pptx")


@pytest.mark.parametrize("filename,data", [
    ("policy.txt", b"Refunds are allowed."),
    ("policy.md", "Refunds are allowed.".encode("utf-16")),
    ("policy.csv", b"Refunds are allowed."),
])
def test_text_formats(filename, data):
    assert extract_document(data, filename) == "Refunds are allowed."


def test_invalid_documents():
    for data, name in [(b"bad", "bad.pdf"), (b"bad", "bad.docx"),
                       (b"bad", "old.ppt"), (b"", "empty.txt"),
                       (b"\xff", "bad.txt"), (b"x" * (MAX_FILE_BYTES + 1), "large.txt")]:
        with pytest.raises(ValueError):
            extract_document(data, name)
    with pytest.raises(ValueError, match="input limit"):
        extract_document(b"too long", "policy.txt", 3)
    with pytest.raises(ValueError, match="No extractable text"):
        extract_document(b"   ", "policy.txt")


def test_wrong_office_type():
    output = BytesIO()
    with ZipFile(output, "w") as archive:
        archive.writestr("other.xml", "<root/>")
    with pytest.raises(ValueError, match="does not match"):
        extract_document(output.getvalue(), "policy.docx")
