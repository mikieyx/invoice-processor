"""Unit tests for duplicate detection logic in Node 2.

Run with:
    pytest tests/test_duplicate_detection.py -v
"""

from pathlib import Path

import pytest

from nodes.node2_rules import evaluate
from schemas.extraction import ExtractionResult
from tests.conftest import BUDGETS, VENDOR_REGISTRY

FIXTURES_DIR = Path(__file__).parent / "fixtures"


def load_extraction(name: str) -> ExtractionResult:
    path = FIXTURES_DIR / "extraction_results" / f"{name}.json"
    return ExtractionResult.model_validate_json(path.read_text())


def run(extraction: ExtractionResult, log: set) -> object:
    return evaluate(extraction, VENDOR_REGISTRY, BUDGETS, log)


class TestDuplicateDetection:
    def test_first_occurrence_is_not_rejected_as_duplicate(self):
        """When the log is empty the first invoice should never be a dupe."""
        result = run(load_extraction("sbs_duplicate"), log=set())
        assert "duplicate" not in result.flags
        # It may still be needs_review for other reasons (high value, etc.)
        assert result.status != "reject" or "duplicate" not in result.flags

    def test_second_occurrence_same_vendor_and_number_is_rejected(self):
        log = {("Superior Building Services LLC", "SBS/2024/Q4/0789")}
        result = run(load_extraction("sbs_duplicate"), log=log)
        assert result.status == "reject"
        assert "duplicate" in result.flags

    def test_same_vendor_different_invoice_number_not_duplicate(self):
        log = {("Superior Building Services LLC", "SBS/2024/Q4/0789")}
        extraction = load_extraction("sbs_duplicate").model_copy(
            update={"invoice_number": "SBS/2024/Q4/9999"}
        )
        result = run(extraction, log=log)
        assert "duplicate" not in result.flags

    def test_same_invoice_number_different_vendor_not_duplicate(self):
        log = {("Superior Building Services LLC", "SBS/2024/Q4/0789")}
        # Give the AWS invoice the same number as the SBS invoice
        extraction = load_extraction("aws").model_copy(
            update={"invoice_number": "SBS/2024/Q4/0789"}
        )
        result = run(extraction, log=log)
        assert "duplicate" not in result.flags

    def test_invoice_with_no_number_never_matches_as_duplicate(self):
        """An invoice missing a number can't be tracked and should not be
        incorrectly flagged as a duplicate."""
        log = {("Amazon Web Services", "42183017")}
        extraction = load_extraction("aws").model_copy(update={"invoice_number": None})
        result = run(extraction, log=log)
        assert "duplicate" not in result.flags

    def test_duplicate_note_contains_vendor_and_number(self):
        log = {("Superior Building Services LLC", "SBS/2024/Q4/0789")}
        result = run(load_extraction("sbs_duplicate"), log=log)
        assert "Superior Building Services LLC" in result.notes
        assert "SBS/2024/Q4/0789" in result.notes
