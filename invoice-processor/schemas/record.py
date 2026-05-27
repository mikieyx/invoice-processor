from typing import Literal, Optional

from pydantic import BaseModel, Field


class InvoiceRecord(BaseModel):
    """Output contract for Node 2 (rules engine). One row in results.csv."""

    source_file: str

    # Extracted / normalized fields
    vendor_name: Optional[str] = None
    invoice_number: Optional[str] = None
    invoice_date: Optional[str] = None
    due_date: Optional[str] = None
    property: Optional[str] = None

    # Category & GL
    service_category: Optional[str] = None
    gl_code: Optional[str] = None

    # Amount
    total_amount_usd: Optional[float] = None

    # Decision
    status: Literal["approve", "needs_review", "reject"]
    requires_board_approval: bool = False

    # Machine-readable flag codes for downstream filtering / reporting
    flags: list[str] = Field(default_factory=list)
    notes: str = ""
