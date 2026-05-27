"""Unit tests for Node 2 (rules engine).

No LLM calls, no API key required — all inputs are Pydantic objects built
from the ground-truth fixture files or constructed inline.

Run with:
    pytest tests/test_node2_rules.py -v
"""

from pathlib import Path

import pytest

from nodes.node2_rules import evaluate
from schemas.extraction import ExtractionResult
from schemas.record import InvoiceRecord
from tests.conftest import BUDGETS, VENDOR_REGISTRY

FIXTURES_DIR = Path(__file__).parent / "fixtures"


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def load_extraction(name: str) -> ExtractionResult:
    path = FIXTURES_DIR / "extraction_results" / f"{name}.json"
    return ExtractionResult.model_validate_json(path.read_text())


def load_expected(name: str) -> InvoiceRecord:
    path = FIXTURES_DIR / "expected_records" / f"{name}.json"
    return InvoiceRecord.model_validate_json(path.read_text())


def run(extraction: ExtractionResult, log: set | None = None) -> InvoiceRecord:
    return evaluate(extraction, VENDOR_REGISTRY, BUDGETS, log or set())


# ---------------------------------------------------------------------------
# Phase 3 gate: verify Pydantic schemas accept all fixture files cleanly
# ---------------------------------------------------------------------------

class TestFixtureSchemaValidation:
    def test_aws_extraction_loads(self):
        r = load_extraction("aws")
        assert r.source_file == "AmazonWebServices.pdf"

    def test_azure_extraction_loads(self):
        r = load_extraction("azure_interior")
        assert r.source_file == "AzureInterior.pdf"

    def test_greenscape_extraction_loads(self):
        r = load_extraction("greenscape")
        assert r.source_file == "GreenScape_Missing_Property_GS_55244.pdf"

    def test_sbs_extraction_loads(self):
        r = load_extraction("sbs_duplicate")
        assert r.source_file == "SBS_Duplicate_2024_Q4_0789.pdf"

    def test_aws_expected_record_loads(self):
        r = load_expected("aws")
        assert r.status == "approve"

    def test_azure_expected_record_loads(self):
        r = load_expected("azure_interior")
        assert r.status == "approve"

    def test_greenscape_expected_record_loads(self):
        r = load_expected("greenscape")
        assert r.status == "needs_review"

    def test_sbs_expected_record_loads(self):
        r = load_expected("sbs_duplicate")
        assert r.status == "reject"


# ---------------------------------------------------------------------------
# Golden-path tests: fixture extraction → expected record
# ---------------------------------------------------------------------------

class TestGoldenPath:
    def test_aws_approves(self):
        result = run(load_extraction("aws"))
        assert result.status == "approve"
        assert result.flags == []
        assert result.requires_board_approval is False
        assert result.service_category == "software"
        assert result.gl_code == "6500"
        assert result.vendor_name == "Amazon Web Services"  # fuzzy-normalised

    def test_azure_interior_approves_building_maintenance(self):
        """Both GPT-4o and Gemini infer building_maintenance from vendor/manifest context.
        Azure Interior is approved for building_maintenance → no flags → approve."""
        result = run(load_extraction("azure_interior"))
        assert result.status == "approve"
        assert result.service_category == "building_maintenance"
        assert result.gl_code == "6300"
        assert result.flags == []
        assert result.requires_board_approval is False

    def test_greenscape_needs_review_no_property(self):
        result = run(load_extraction("greenscape"))
        assert result.status == "needs_review"
        assert "property_undetermined" in result.flags
        assert result.property is None

    def test_sbs_duplicate_rejected(self):
        log = {("Superior Building Services LLC", "SBS/2024/Q4/0789")}
        result = run(load_extraction("sbs_duplicate"), log=log)
        assert result.status == "reject"
        assert "duplicate" in result.flags


# ---------------------------------------------------------------------------
# Reject conditions
# ---------------------------------------------------------------------------

class TestRejectConditions:
    def test_unknown_vendor_rejected(self):
        extraction = load_extraction("aws").model_copy(
            update={"vendor_name": "Totally Unknown Co XYZ"}
        )
        result = run(extraction)
        assert result.status == "reject"
        assert "unknown_vendor" in result.flags

    def test_negative_amount_rejected(self):
        extraction = load_extraction("aws").model_copy(
            update={"total_amount_usd": -10.00}
        )
        result = run(extraction)
        assert result.status == "reject"
        assert "invalid_amount" in result.flags

    def test_duplicate_detection_rejects(self):
        extraction = load_extraction("sbs_duplicate")
        log = {("Superior Building Services LLC", "SBS/2024/Q4/0789")}
        result = run(extraction, log=log)
        assert result.status == "reject"
        assert "duplicate" in result.flags

    def test_no_duplicate_without_log_entry(self):
        """First time we see this vendor+number — should not be rejected as dupe."""
        result = run(load_extraction("sbs_duplicate"), log=set())
        assert "duplicate" not in result.flags
        assert result.status != "reject"


# ---------------------------------------------------------------------------
# needs_review conditions
# ---------------------------------------------------------------------------

class TestNeedsReviewConditions:
    def test_missing_invoice_number_flagged(self):
        extraction = load_extraction("aws").model_copy(update={"invoice_number": None})
        result = run(extraction)
        assert result.status == "needs_review"
        assert "missing_invoice_number" in result.flags

    def test_missing_due_date_flagged(self):
        extraction = load_extraction("aws").model_copy(update={"due_date": None})
        result = run(extraction)
        assert result.status == "needs_review"
        assert "missing_due_date" in result.flags

    def test_property_undetermined_flagged(self):
        extraction = load_extraction("aws").model_copy(
            update={"property_name": None, "property_source": None}
        )
        result = run(extraction)
        assert result.status == "needs_review"
        assert "property_undetermined" in result.flags

    def test_foreign_currency_flagged(self):
        extraction = load_extraction("aws").model_copy(
            update={"currency_detected": "EUR", "total_amount_usd": None}
        )
        result = run(extraction)
        assert result.status == "needs_review"
        assert "foreign_currency_unresolved" in result.flags

    def test_vendor_category_mismatch_flagged(self):
        # GreenScape is only approved for landscaping; give it software
        extraction = load_extraction("greenscape").model_copy(
            update={
                "property_name": "Cedar Ridge HOA",
                "inferred_service_category": "software",
            }
        )
        result = run(extraction)
        assert "vendor_category_mismatch" in result.flags

    def test_capital_repair_flagged(self):
        # Summit Elevator Group is approved for capital_repair
        extraction = load_extraction("aws").model_copy(
            update={
                "vendor_name": "Summit Elevator Group",
                "inferred_service_category": "capital_repair",
                "total_amount_usd": 500.00,
            }
        )
        result = run(extraction)
        assert "capital_repair" in result.flags
        assert result.status == "needs_review"

    def test_low_text_pdf_flagged(self):
        extraction = load_extraction("aws").model_copy(update={"low_text_pdf": True})
        result = run(extraction)
        assert "low_text_pdf" in result.flags
        assert result.status == "needs_review"

    def test_low_confidence_flagged(self):
        extraction = load_extraction("aws").model_copy(
            update={"extraction_confidence": "low"}
        )
        result = run(extraction)
        assert "low_text_pdf" in result.flags

    def test_amount_exceeds_budget_flagged(self):
        # Cedar Ridge landscaping budget = $1,800; send $2,000
        extraction = load_extraction("greenscape").model_copy(
            update={
                "property_name": "Cedar Ridge HOA",
                "total_amount_usd": 2000.00,
            }
        )
        result = run(extraction)
        assert "exceeds_budget" in result.flags
        assert result.status == "needs_review"

    def test_amount_under_budget_not_flagged(self):
        # Cedar Ridge landscaping budget = $1,800; send $1,500
        extraction = load_extraction("greenscape").model_copy(
            update={
                "property_name": "Cedar Ridge HOA",
                "total_amount_usd": 1500.00,
            }
        )
        result = run(extraction)
        assert "exceeds_budget" not in result.flags

    def test_high_value_at_threshold_flagged(self):
        # Exactly $2,500 triggers high_value
        extraction = load_extraction("aws").model_copy(
            update={"total_amount_usd": 2500.00}
        )
        result = run(extraction)
        assert "high_value" in result.flags
        assert result.status == "needs_review"

    def test_high_value_below_threshold_not_flagged(self):
        extraction = load_extraction("aws").model_copy(
            update={"total_amount_usd": 2499.99}
        )
        result = run(extraction)
        assert "high_value" not in result.flags


# ---------------------------------------------------------------------------
# Board approval
# ---------------------------------------------------------------------------

class TestBoardApproval:
    def test_board_approval_triggered_by_high_value(self):
        extraction = load_extraction("sbs_duplicate")
        result = run(extraction, log=set())  # not a duplicate yet
        assert result.requires_board_approval is True
        assert "high_value" in result.flags

    def test_board_approval_triggered_by_capital_repair(self):
        # Summit Elevator Group, small amount but capital_repair category
        extraction = load_extraction("aws").model_copy(
            update={
                "vendor_name": "Summit Elevator Group",
                "inferred_service_category": "capital_repair",
                "total_amount_usd": 100.00,
            }
        )
        result = run(extraction)
        assert result.requires_board_approval is True

    def test_board_approval_triggered_by_budget_overrun(self):
        extraction = load_extraction("greenscape").model_copy(
            update={
                "property_name": "Cedar Ridge HOA",
                "total_amount_usd": 2000.00,  # over $1,800 budget
            }
        )
        result = run(extraction)
        assert result.requires_board_approval is True

    def test_board_approval_false_for_small_clean_invoice(self):
        result = run(load_extraction("aws"))
        assert result.requires_board_approval is False


# ---------------------------------------------------------------------------
# Vendor name fuzzy matching
# ---------------------------------------------------------------------------

class TestVendorFuzzyMatch:
    def test_vendor_with_inc_suffix_matches(self):
        """'Amazon Web Services, Inc.' should match 'Amazon Web Services'."""
        result = run(load_extraction("aws"))
        assert result.vendor_name == "Amazon Web Services"
        assert result.status != "reject"

    def test_completely_unknown_vendor_rejects(self):
        extraction = load_extraction("aws").model_copy(
            update={"vendor_name": "Random Plumbing Co 99"}
        )
        result = run(extraction)
        assert result.status == "reject"
        assert "unknown_vendor" in result.flags
