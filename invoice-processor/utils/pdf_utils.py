"""PDF text extraction and page-to-image rendering using PyMuPDF (fitz)."""

from __future__ import annotations

import base64
from pathlib import Path

import fitz  # pymupdf


def extract_text(pdf_path: str | Path) -> str:
    """Return all extractable text from a PDF, concatenated across pages."""
    doc = fitz.open(str(pdf_path))
    pages = [page.get_text() for page in doc]
    doc.close()
    return "\n".join(pages).strip()


def render_to_base64_images(pdf_path: str | Path, dpi: int = 150) -> list[str]:
    """Render every page of a PDF to a base64-encoded PNG string.

    Returns one string per page. For most invoices this is a single element.
    DPI of 150 gives a good balance between detail and token cost.
    """
    doc = fitz.open(str(pdf_path))
    images: list[str] = []
    for page in doc:
        pix = page.get_pixmap(dpi=dpi)
        img_bytes = pix.tobytes("png")
        images.append(base64.b64encode(img_bytes).decode("utf-8"))
    doc.close()
    return images


def is_low_text_pdf(pdf_path: str | Path, min_chars: int = 50) -> bool:
    """Return True when the PDF has less than min_chars of extractable text.

    Used as a cheap pre-flight check before sending to the LLM so the prompt
    can carry accurate metadata about the document quality.
    """
    return len(extract_text(pdf_path)) < min_chars
