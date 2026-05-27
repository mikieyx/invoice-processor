"""Node 2: Rules Engine.

Pure-Python, deterministic evaluation of an ExtractionResult against the
HOA invoice decision rules defined in hoa_invoice_rules.md.

No LLM calls are made here.
"""

from __future__ import annotations

from typing import Optional

from rapidfuzz import fuzz, process

import config
from schemas.extraction import ExtractionResult
from schemas.record import InvoiceRecord

# ---------------------------------------------------------------------------
# GL code lookup
# ---------------------------------------------------------------------------
GL_CODES: dict[str, str] = {
    "landscaping": "6100",
    "pool_maintenance": "6200",
    "building_maintenance": "6300",
    "utilities": "6400",
    "software": "6500",
    "capital_repair": "7100",
    "unknown": "",
}


# ---------------------------------------------------------------------------
# Vendor name normalisation
# ---------------------------------------------------------------------------

def find_vendor_match(
    vendor_name: Optional[str],
    vendor_registry: dict[str, dict],
) -> Optional[str]:
    """Return the registry key that best matches vendor_name, or None.

    Tries an exact match first, then falls back to token-sort-ratio fuzzy
    matching with the configured threshold.
    """
    if not vendor_name:
        return None
    if vendor_name in vendor_registry:
        return vendor_name

    result = process.extractOne(
        vendor_name,
        vendor_registry.keys(),
        scorer=fuzz.token_sort_ratio,
    )
    if result and result[1] >= config.VENDOR_FUZZY_MATCH_THRESHOLD:
        return result[0]
    return None


# ---------------------------------------------------------------------------
# Helper: build a reject record quickly
# ---------------------------------------------------------------------------

def _reject(
    extraction: ExtractionResult,
    matched_vendor: Optional[str],
    flags: list[str],
    notes: str = "",
    service_category: Optional[str] = None,
    gl_code: Optional[str] = None,
) -> InvoiceRecord:
    return InvoiceRecord(
        source_file=extraction.source_file,
        vendor_name=matched_vendor or extraction.vendor_name,
        invoice_number=extraction.invoice_number,
        invoice_date=extraction.invoice_date,
        due_date=extraction.due_date,
        property=extraction.property_name,
        service_category=service_category or extraction.inferred_service_category,
        gl_code=gl_code,
        total_amount_usd=extraction.total_amount_usd,
        status="reject",
        requires_board_approval=False,
        flags=flags,
        notes=notes,
    )


# ---------------------------------------------------------------------------
# Main evaluation function
# ---------------------------------------------------------------------------

def evaluate(
    extraction: ExtractionResult,
    vendor_registry: dict[str, dict],
    budgets: dict[tuple[str, str], float],
    duplicate_log: set[tuple[str, str]],
) -> InvoiceRecord:
    """Apply all decision rules and return a fully-populated InvoiceRecord.

    Rules are applied in the order specified in hoa_invoice_rules.md:
      1. Reject conditions (short-circuit)
      2. needs_review conditions (accumulate flags)
      3. Board approval flag
      4. Otherwise → approve
    """

    # ------------------------------------------------------------------
    # STEP 1 — Vendor normalisation
    # ------------------------------------------------------------------
    matched_vendor = find_vendor_match(extraction.vendor_name, vendor_registry)

    # ------------------------------------------------------------------
    # STEP 2 — REJECT: vendor not in registry
    # ------------------------------------------------------------------
    if matched_vendor is None:
        return _reject(
            extraction,
            matched_vendor=None,
            flags=["unknown_vendor"],
            notes=f"Vendor '{extraction.vendor_name}' not found in registry.",
        )

    # ------------------------------------------------------------------
    # STEP 3 — REJECT: amount negative or cannot be parsed
    # ------------------------------------------------------------------
    if extraction.total_amount_usd is not None and extraction.total_amount_usd < 0:
        return _reject(
            extraction,
            matched_vendor=matched_vendor,
            flags=["invalid_amount"],
            notes="Invoice total is negative.",
        )

    # ------------------------------------------------------------------
    # STEP 4 — REJECT: duplicate
    # ------------------------------------------------------------------
    if extraction.invoice_number and (
        matched_vendor,
        extraction.invoice_number,
    ) in duplicate_log:
        return _reject(
            extraction,
            matched_vendor=matched_vendor,
            flags=["duplicate"],
            notes=f"Duplicate of {matched_vendor} / {extraction.invoice_number}",
            service_category=extraction.inferred_service_category,
            gl_code=GL_CODES.get(extraction.inferred_service_category or "unknown", ""),
        )

    # ------------------------------------------------------------------
    # STEP 5 — Resolve effective values
    # ------------------------------------------------------------------
    vendor_info = vendor_registry[matched_vendor]
    approved_cats: list[str] = vendor_info["approved_categories"]
    category: str = extraction.inferred_service_category or "unknown"
    gl_code: str = GL_CODES.get(category, "")
    effective_property = extraction.property_name

    # ------------------------------------------------------------------
    # STEP 6 — NEEDS_REVIEW: accumulate flags
    # ------------------------------------------------------------------
    flags: list[str] = []

    # Low-text / unreadable PDF
    if extraction.low_text_pdf or extraction.extraction_confidence == "low":
        flags.append("low_text_pdf")

    # Property undetermined
    if not effective_property:
        flags.append("property_undetermined")

    # Missing invoice number
    if not extraction.invoice_number:
        flags.append("missing_invoice_number")

    # Missing due date
    if not extraction.due_date:
        flags.append("missing_due_date")

    # Vendor not approved for inferred category
    if category not in approved_cats:
        flags.append("vendor_category_mismatch")

    # Foreign currency that couldn't be normalised to USD
    if extraction.currency_detected and extraction.currency_detected.upper() != "USD":
        if extraction.total_amount_usd is None:
            flags.append("foreign_currency_unresolved")

    # Budget exceeded
    if effective_property and category not in ("unknown",):
        budget = budgets.get((effective_property, category))
        if budget is not None and extraction.total_amount_usd is not None:
            if extraction.total_amount_usd > budget:
                flags.append("exceeds_budget")

    # Amount >= $2,500
    if (
        extraction.total_amount_usd is not None
        and extraction.total_amount_usd >= config.BOARD_APPROVAL_THRESHOLD
    ):
        flags.append("high_value")

    # Capital repair
    if category == "capital_repair":
        flags.append("capital_repair")

    # ------------------------------------------------------------------
    # STEP 7 — Board approval flag
    # ------------------------------------------------------------------
    requires_board = (
        "high_value" in flags
        or "capital_repair" in flags
        or "exceeds_budget" in flags
    )

    # ------------------------------------------------------------------
    # STEP 8 — Final status
    # ------------------------------------------------------------------
    status = "needs_review" if flags else "approve"

    return InvoiceRecord(
        source_file=extraction.source_file,
        vendor_name=matched_vendor,
        invoice_number=extraction.invoice_number,
        invoice_date=extraction.invoice_date,
        due_date=extraction.due_date,
        property=effective_property,
        service_category=category,
        gl_code=gl_code,
        total_amount_usd=extraction.total_amount_usd,
        status=status,
        requires_board_approval=requires_board,
        flags=flags,
        notes="",
    )
