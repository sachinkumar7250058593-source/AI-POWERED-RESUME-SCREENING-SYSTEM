import io
import os
import re
from dataclasses import dataclass
from pathlib import Path

import pymupdf
from PIL import Image
import pytesseract
from docx import Document

MAX_FILE_SIZE = 5 * 1024 * 1024
ALLOWED_EXTENSIONS = {".pdf", ".docx"}
MIN_READABLE_TEXT = 40
MAX_OCR_PAGES = 20
MAX_OCR_PIXELS_PER_PAGE = 25_000_000
OCR_RENDER_SCALE = 220 / 72


@dataclass(frozen=True)
class ResumeExtraction:
    text: str
    method: str
    ocr_pages: int = 0


class ResumeParseError(ValueError):
    pass


def extract_resume_document(filename: str, content: bytes) -> ResumeExtraction:
    extension = Path(filename).suffix.lower()
    if extension not in ALLOWED_EXTENSIONS:
        raise ResumeParseError("Upload a PDF or DOCX resume.")
    if not content:
        raise ResumeParseError("The uploaded file is empty.")
    if len(content) > MAX_FILE_SIZE:
        raise ResumeParseError("Resume files must be 5 MB or smaller.")

    ocr_pages = 0
    try:
        if extension == ".pdf":
            if not content.startswith(b"%PDF-"):
                raise ResumeParseError("This file is not a valid PDF.")
            with pymupdf.open(stream=content, filetype="pdf") as document:
                text = "\n".join(page.get_text() for page in document)
                method = "native_text"
                ocr_pages = 0
                if len(text.strip()) < MIN_READABLE_TEXT:
                    native_text = text
                    text, ocr_pages = _extract_with_ocr(document, native_text)
                    if ocr_pages:
                        method = "mixed" if native_text.strip() else "ocr"
        else:
            if not content.startswith(b"PK"):
                raise ResumeParseError("This file is not a valid DOCX document.")
            document = Document(io.BytesIO(content))
            paragraphs = [paragraph.text for paragraph in document.paragraphs]
            table_text = [
                " ".join(cell.text for row in table.rows for cell in row.cells)
                for table in document.tables
            ]
            text = "\n".join(paragraphs + table_text)
            method = "native_text"
    except ResumeParseError:
        raise
    except Exception as error:
        raise ResumeParseError("We couldn't read this document. Try exporting it again as PDF or DOCX.") from error

    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    if len(text) < MIN_READABLE_TEXT:
        if extension == ".pdf":
            raise ResumeParseError(
                "We couldn't find enough readable text, even after checking the PDF for OCR content. "
                "If this is a scan, install Tesseract OCR and upload it again."
            )
        raise ResumeParseError("We couldn't find enough readable text in this document.")
    return ResumeExtraction(text[:100_000], method, ocr_pages)


def extract_resume_text(filename: str, content: bytes) -> str:
    return extract_resume_document(filename, content).text


def _extract_with_ocr(document: pymupdf.Document, native_text: str) -> tuple[str, int]:
    if document.page_count > MAX_OCR_PAGES:
        page_label = "page" if MAX_OCR_PAGES == 1 else "pages"
        raise ResumeParseError(
            f"Scanned PDFs can contain at most {MAX_OCR_PAGES} {page_label} for OCR."
        )
    configured_command = os.getenv("TESSERACT_CMD", "").strip()
    if configured_command:
        pytesseract.pytesseract.tesseract_cmd = configured_command
    ocr_text = []
    try:
        for page in document:
            width = page.rect.width * OCR_RENDER_SCALE
            height = page.rect.height * OCR_RENDER_SCALE
            if width * height > MAX_OCR_PIXELS_PER_PAGE:
                raise ResumeParseError(
                    "This PDF has a page that is too large to safely OCR. Export it at a standard page size and retry."
                )
            pixmap = page.get_pixmap(
                matrix=pymupdf.Matrix(OCR_RENDER_SCALE, OCR_RENDER_SCALE),
                alpha=False,
            )
            image = Image.frombytes("RGB", (pixmap.width, pixmap.height), pixmap.samples)
            ocr_text.append(
                pytesseract.image_to_string(
                    image,
                    lang=os.getenv("RESUMEAI_OCR_LANGUAGE", "eng"),
                    timeout=20,
                )
            )
    except ResumeParseError:
        raise
    except pytesseract.TesseractNotFoundError as error:
        raise ResumeParseError(
            "We couldn't find enough readable text in this PDF because Tesseract was not found. "
            "Install Tesseract OCR or set TESSERACT_CMD to process scanned PDFs."
        ) from error
    except (pytesseract.TesseractError, RuntimeError) as error:
        raise ResumeParseError(
            "OCR could not read this PDF. Check the Tesseract installation and try a clearer scan."
        ) from error

    extracted = "\n".join(ocr_text).strip()
    if not extracted:
        return native_text, 0
    return "\n".join(part for part in (native_text, extracted) if part.strip()), len(ocr_text)
