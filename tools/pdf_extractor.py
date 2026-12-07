"""
tools/pdf_extractor.py - TOOL 1: PDF Extractor (deterministic, no AI).

Input : the uploaded PDF (name + bytes)
Output: page-by-page text with page numbers, plus document metadata.

The PDF is opened from memory only - it is never saved to disk and its
content is never executed.
"""

import pymupdf  # PyMuPDF (older tutorials call it "fitz", which is now deprecated)

import config
from utils.text_processing import clean_text

# A page with fewer characters than this is treated as "no real text".
MIN_CHARS_PER_PAGE = 20


class PDFProcessingError(Exception):
    """Raised with a user-friendly message when a PDF cannot be used."""


def validate_upload(file_name: str, file_bytes: bytes) -> None:
    """Check file type and size BEFORE trying to parse the PDF."""
    if not file_name.lower().endswith(".pdf"):
        raise PDFProcessingError("Unsupported file type. Please upload a PDF file (.pdf).")
    if len(file_bytes) == 0:
        raise PDFProcessingError("The uploaded file is empty (0 bytes).")
    if len(file_bytes) > config.MAX_FILE_SIZE_BYTES:
        size_mb = len(file_bytes) / (1024 * 1024)
        raise PDFProcessingError(
            f"The file is {size_mb:.2f} MB. The maximum allowed size is "
            f"{config.MAX_FILE_SIZE_MB} MB."
        )
    # Every real PDF starts with the "%PDF" signature (magic bytes).
    if not file_bytes[:1024].lstrip().startswith(b"%PDF"):
        raise PDFProcessingError(
            "This file does not look like a valid PDF (missing PDF header). "
            "It may be corrupted or renamed from another format."
        )


def extract_pdf(file_name: str, file_bytes: bytes) -> dict:
    """Validate the PDF and extract its text page by page.

    Returns a dictionary:
        {
          "file_name": ..., "total_pages": int, "extracted_pages": int,
          "pages": [{"page_number": 1, "text": "...", "char_count": 123}, ...],
          "metadata": {"title": ..., "author": ...},
          "total_chars": int,
        }
    """
    validate_upload(file_name, file_bytes)

    try:
        document = pymupdf.open(stream=file_bytes, filetype="pdf")
    except Exception:
        raise PDFProcessingError(
            "The PDF could not be opened. The file may be corrupted or damaged."
        ) from None

    try:
        if document.needs_pass:
            raise PDFProcessingError(
                "This PDF is password-protected. Please upload an unlocked copy."
            )
        total_pages = document.page_count
        if total_pages == 0:
            raise PDFProcessingError("The PDF contains no pages.")
        if total_pages > config.MAX_PAGES:
            raise PDFProcessingError(
                f"The PDF has {total_pages} pages. The limit is {config.MAX_PAGES} pages "
                "for a single research paper."
            )

        pages = []
        for index in range(total_pages):
            try:
                raw_text = document.load_page(index).get_text("text")
            except Exception:
                raw_text = ""  # one damaged page should not stop the whole paper
            text = clean_text(raw_text)
            pages.append(
                {"page_number": index + 1, "text": text, "char_count": len(text)}
            )

        metadata = document.metadata or {}
    finally:
        document.close()

    extracted_pages = sum(1 for p in pages if p["char_count"] >= MIN_CHARS_PER_PAGE)
    total_chars = sum(p["char_count"] for p in pages)

    # No usable text at all -> almost certainly a scanned (image-only) PDF.
    if extracted_pages == 0:
        raise PDFProcessingError(
            "No extractable text was found. This looks like a scanned (image-only) PDF. "
            "ResearchMate AI currently supports text-based PDFs only; OCR (optical "
            "character recognition) is not included in this version. Try a digital "
            "copy of the paper (for example from arXiv or the publisher's website)."
        )

    return {
        "file_name": file_name,
        "total_pages": total_pages,
        "extracted_pages": extracted_pages,
        "pages": pages,
        "metadata": {
            "title": (metadata.get("title") or "").strip(),
            "author": (metadata.get("author") or "").strip(),
        },
        "total_chars": total_chars,
        # True if some pages had no text (e.g. figures-only or scanned pages).
        "has_empty_pages": extracted_pages < total_pages,
    }
