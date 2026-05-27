"""Node 1: PDF Extraction Agent.

Sends each invoice to a vision-capable LLM (via OpenRouter) and returns a
validated ExtractionResult. Every PDF page is rendered to a base64 PNG image
so the same code path works for both text-based and scanned PDFs.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from openai import OpenAI
from pydantic import ValidationError

import config
from schemas.extraction import ExtractionResult
from utils.pdf_utils import extract_text, is_low_text_pdf, render_to_base64_images

# ---------------------------------------------------------------------------
# OpenRouter client (OpenAI-compatible API)
# ---------------------------------------------------------------------------
_client: OpenAI | None = None


def _get_client() -> OpenAI:
    global _client
    if _client is None:
        if not config.OPENROUTER_API_KEY:
            raise RuntimeError(
                "OPENROUTER_API_KEY is not set. "
                "Copy .env.example → .env and add your key."
            )
        _client = OpenAI(
            base_url=config.OPENROUTER_BASE_URL,
            api_key=config.OPENROUTER_API_KEY,
        )
    return _client


# ---------------------------------------------------------------------------
# Extraction schema description injected into the prompt
# ---------------------------------------------------------------------------
_SCHEMA_DESCRIPTION = """
{
  "source_file": "string — filename as-is",
  "vendor_name": "string or null — vendor name exactly as it appears",
  "invoice_number": "string or null",
  "invoice_date": "string or null — ISO YYYY-MM-DD",
  "due_date": "string or null — ISO YYYY-MM-DD",
  "property_name": "string or null — HOA property name",
  "property_source": "\"invoice\" | \"manifest_hint\" | null",
  "line_items": [{"description": "string", "amount": "number or null"}],
  "total_amount_raw": "string or null — amount exactly as printed",
  "total_amount_usd": "number or null — null if cannot normalize to USD",
  "currency_detected": "string or null — e.g. \"USD\", \"EUR\"",
  "language_detected": "string or null — ISO 639-1 e.g. \"en\", \"de\"",
  "inferred_service_category": "one of: landscaping | pool_maintenance | building_maintenance | utilities | software | capital_repair | unknown",
  "extraction_confidence": "\"high\" | \"medium\" | \"low\"",
  "low_text_pdf": "boolean — true if the PDF appears to be a scanned image",
  "notes": "string — any caveats or observations"
}
""".strip()

_SYSTEM_PROMPT = """\
You are an invoice data extraction agent for an HOA management company.
Extract structured fields from the invoice document provided as page images.
The extracted text (if any) is also provided as a hint, but the images are authoritative.

Rules:
- Output ONLY valid JSON matching the schema. No markdown, no extra text.
- Use null for any field you cannot determine with reasonable confidence.
- Set extraction_confidence to "high" if all key fields are clearly readable,
  "medium" if some fields required inference, or "low" if the document is
  unclear, heavily image-based, or key fields are missing.
- Set low_text_pdf to true when the PDF is a scanned image with little text.
- For invoice_date and due_date use ISO format YYYY-MM-DD.
- If the property name appears in the PDF body, set property_source to "invoice".
  If you are using the manifest hint, set property_source to "manifest_hint".
- For inferred_service_category, use: landscaping, pool_maintenance,
  building_maintenance, utilities, software, capital_repair, or unknown.
- If the currency is not USD and you cannot reliably convert the amount, set
  total_amount_usd to null.
- For non-English invoices, map foreign field labels to the correct fields.
  Common mappings: Rechnungsnr. = invoice_number, Rechnungsdatum = invoice_date,
  Kundennr. = customer number (NOT invoice_number), Zahlungsziel = due_date.
- notes must always be a string. Use an empty string "" if you have nothing to add.
"""


# ---------------------------------------------------------------------------
# Main extraction function
# ---------------------------------------------------------------------------

def extract(
    pdf_path: str | Path,
    manifest_row: dict[str, str],
    max_retries: int = 2,
) -> ExtractionResult:
    """Call the LLM to extract invoice fields from a PDF.

    Args:
        pdf_path: Path to the PDF file.
        manifest_row: The corresponding row from invoice_intake_manifest.csv.
        max_retries: Number of times to retry on validation failure.

    Returns:
        A validated ExtractionResult.
    """
    pdf_path = Path(pdf_path)
    source_file = pdf_path.name

    # Pre-flight: extract text and render images
    raw_text = extract_text(pdf_path)
    low_text = is_low_text_pdf(pdf_path)
    images = render_to_base64_images(pdf_path)

    property_hint = manifest_row.get("property_hint", "") or ""
    notes = manifest_row.get("notes", "") or ""

    user_text = (
        f"source_file: {source_file}\n"
        f"property_hint (from intake manifest): {property_hint or 'not provided'}\n"
        f"intake_notes: {notes or 'none'}\n\n"
        f"Extracted text from PDF (may be empty if scanned):\n"
        f"---\n{raw_text or '(no extractable text)'}\n---\n\n"
        f"Output JSON matching this schema:\n{_SCHEMA_DESCRIPTION}"
    )

    # Build message content: text + one image per page
    content: list[dict] = [{"type": "text", "text": user_text}]
    for img_b64 in images:
        content.append(
            {
                "type": "image_url",
                "image_url": {"url": f"data:image/png;base64,{img_b64}", "detail": "high"},
            }
        )

    last_error: Exception | None = None
    for attempt in range(max_retries + 1):
        try:
            response = _get_client().chat.completions.create(
                model=config.EXTRACTION_MODEL,
                messages=[
                    {"role": "system", "content": _SYSTEM_PROMPT},
                    {"role": "user", "content": content},
                ],
                response_format={"type": "json_object"},
                temperature=0,
            )
            raw_json = response.choices[0].message.content or "{}"
            data = json.loads(raw_json)
            data["source_file"] = source_file  # always authoritative from our side
            if low_text and not data.get("low_text_pdf"):
                data["low_text_pdf"] = True
            return ExtractionResult.model_validate(data)

        except (ValidationError, json.JSONDecodeError, KeyError) as exc:
            last_error = exc
            print(
                f"  [Node1] Attempt {attempt + 1} failed for {source_file}: {exc}",
                file=sys.stderr,
            )

    # If all retries exhausted, return a minimal low-confidence result
    print(
        f"  [Node1] All retries exhausted for {source_file}. "
        "Returning low-confidence stub.",
        file=sys.stderr,
    )
    return ExtractionResult(
        source_file=source_file,
        extraction_confidence="low",
        low_text_pdf=low_text,
        notes=f"Extraction failed after {max_retries + 1} attempts: {last_error}",
    )
