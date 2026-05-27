from typing import Literal, Optional

from pydantic import BaseModel, Field, field_validator


class LineItem(BaseModel):
    description: str
    amount: Optional[float] = None


class ExtractionResult(BaseModel):
    """Output contract for Node 1 (PDF extraction agent)."""

    source_file: str

    # Vendor
    vendor_name: Optional[str] = None

    # Invoice header fields
    invoice_number: Optional[str] = None
    invoice_date: Optional[str] = None  # ISO YYYY-MM-DD
    due_date: Optional[str] = None  # ISO YYYY-MM-DD

    # Property
    property_name: Optional[str] = None
    # "invoice"       → property name was found in the PDF itself
    # "manifest_hint" → property name came from the intake manifest hint
    # None            → property could not be determined
    property_source: Optional[Literal["invoice", "manifest_hint"]] = None

    # Line items and amounts
    line_items: list[LineItem] = Field(default_factory=list)
    total_amount_raw: Optional[str] = None  # exactly as it appears in the PDF
    total_amount_usd: Optional[float] = None  # None if cannot normalize to USD
    currency_detected: Optional[str] = None  # e.g. "USD", "EUR"
    language_detected: Optional[str] = None  # ISO 639-1, e.g. "en", "de"

    # Inferred category (one of the GL categories or "unknown")
    inferred_service_category: Optional[str] = None

    # Extraction quality signals
    extraction_confidence: Literal["high", "medium", "low"] = "high"
    low_text_pdf: bool = False  # True when the PDF is a scanned image

    notes: str = ""

    @field_validator("notes", mode="before")
    @classmethod
    def coerce_notes_null(cls, v: object) -> str:
        """LLMs sometimes return null for optional text fields; treat as empty."""
        return "" if v is None else v
