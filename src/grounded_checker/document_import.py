"""Extract editable plain text from local document uploads."""

from io import BytesIO
from pathlib import PurePosixPath
from zipfile import BadZipFile, ZipFile

MAX_FILE_BYTES = 10 * 1024 * 1024
SUPPORTED_EXTENSIONS = {".pdf", ".docx", ".pptx", ".txt", ".md", ".csv"}


def _check_office_archive(data: bytes, required_part: str) -> None:
    """Reject oversized or unexpected Office archives before parsing."""
    try:
        with ZipFile(BytesIO(data)) as archive:
            entries = archive.infolist()
            if len(entries) > 3000 or sum(item.file_size for item in entries) > 50_000_000:
                raise ValueError("The document expands beyond the allowed size.")
            if any(item.flag_bits & 1 for item in entries):
                raise ValueError("Password-protected documents are not supported.")
            if required_part not in archive.namelist():
                raise ValueError("The file does not match its document type.")
    except BadZipFile as error:
        raise ValueError("The Office document is damaged or invalid.") from error


def _word_text(data: bytes) -> str:
    from docx import Document
    from docx.table import Table

    document = Document(BytesIO(data))
    parts = []
    for block in document.iter_inner_content():
        if isinstance(block, Table):
            parts.extend(" | ".join(cell.text for cell in row.cells) for row in block.rows)
        else:
            parts.append(block.text)
    return "\n".join(part for part in parts if part.strip())


def _slides_text(data: bytes) -> str:
    from pptx import Presentation
    from pptx.enum.shapes import MSO_SHAPE_TYPE

    def shape_text(shapes):
        for shape in shapes:
            if shape.shape_type == MSO_SHAPE_TYPE.GROUP:
                yield from shape_text(shape.shapes)
            elif shape.has_table:
                for row in shape.table.rows:
                    yield " | ".join(cell.text for cell in row.cells)
            elif shape.has_text_frame:
                yield shape.text_frame.text

    slides = Presentation(BytesIO(data)).slides
    return "\n\n".join("\n".join(shape_text(slide.shapes)) for slide in slides)


def extract_document(data: bytes, filename: str, max_characters: int = 100_000) -> str:
    """Extract text without writing uploads to disk or executing document content."""
    extension = PurePosixPath(filename.replace("\\", "/")).suffix.lower()
    if extension not in SUPPORTED_EXTENSIONS:
        raise ValueError("Unsupported file type. Use PDF, DOCX, PPTX, TXT, MD or CSV. Save legacy DOC/PPT files in the newer format.")
    if not data or len(data) > MAX_FILE_BYTES:
        raise ValueError("Choose a non-empty file no larger than 10 MB.")
    try:
        if extension in {".txt", ".md", ".csv"}:
            text = data.decode("utf-16" if data.startswith((b"\xff\xfe", b"\xfe\xff")) else "utf-8-sig")
        elif extension == ".docx":
            _check_office_archive(data, "word/document.xml")
            text = _word_text(data)
        elif extension == ".pptx":
            _check_office_archive(data, "ppt/presentation.xml")
            text = _slides_text(data)
        else:
            from pypdf import PdfReader

            if not data.lstrip().startswith(b"%PDF-"):
                raise ValueError("The file does not match its PDF type.")
            reader = PdfReader(BytesIO(data))
            if reader.is_encrypted:
                raise ValueError("Password-protected PDFs are not supported.")
            if len(reader.pages) > 200:
                raise ValueError("PDFs may contain at most 200 pages.")
            pages = []
            length = 0
            for page in reader.pages:
                page_text = page.extract_text() or ""
                length += len(page_text) + 2
                if length > max_characters + 2:
                    raise ValueError("Extracted text exceeds the input limit.")
                pages.append(page_text)
            text = "\n\n".join(pages)
    except ValueError:
        raise
    except Exception as error:
        raise ValueError("Could not read this document. Check that it is valid and not password-protected.") from error
    text = text.strip()
    if not text:
        raise ValueError("No extractable text found. Scanned PDFs and images require OCR first.")
    if len(text) > max_characters:
        raise ValueError("Extracted text exceeds the input limit.")
    return text
