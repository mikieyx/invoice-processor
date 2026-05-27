"""Integration tests for Node 1 (LLM extraction agent).

These tests make REAL API calls to OpenRouter and require a valid
OPENROUTER_API_KEY in your .env file.

They are skipped by default. Run them explicitly with:
    pytest tests/test_node1_extraction.py -v -m integration

Or run all tests including integration:
    pytest -v -m "integration or not integration"
"""

from pathlib import Path

import pytest

from schemas.extraction import ExtractionResult

pytestmark = pytest.mark.integration

FIXTURES_DIR = Path(__file__).parent / "fixtures"
INVOICES_DIR = Path(__file__).parent.parent.parent / "invoices"


def load_expected_extraction(name: str) -> ExtractionResult:
    path = FIXTURES_DIR / "extraction_results" / f"{name}.json"
    return ExtractionResult.model_validate_json(path.read_text())


@pytest.fixture(scope="module")
def node1():
    """Import lazily so missing API key doesn't break unit-test collection."""
    from nodes.node1_extraction import extract
    return extract


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

MANIFEST_ROWS = {
    "AmazonWebServices.pdf": {
        "source_file": "AmazonWebServices.pdf",
        "received_date": "2026-05-20",
        "property_hint": "Cedar Ridge HOA",
        "notes": "Cloud hosting for HOA resident portal.",
    },
    "AzureInterior.pdf": {
        "source_file": "AzureInterior.pdf",
        "received_date": "2026-05-20",
        "property_hint": "Parkside Commons HOA",
        "notes": "Amenity room supplies and minor maintenance.",
    },
    "GreenScape_Missing_Property_GS_55244.pdf": {
        "source_file": "GreenScape_Missing_Property_GS_55244.pdf",
        "received_date": "2026-05-21",
        "property_hint": "",
        "notes": "Vendor did not include property name in invoice or email context.",
    },
    "SBS_Duplicate_2024_Q4_0789.pdf": {
        "source_file": "SBS_Duplicate_2024_Q4_0789.pdf",
        "received_date": "2026-05-21",
        "property_hint": "Cedar Ridge HOA",
        "notes": "Duplicate copy of Superior Building Services invoice.",
    },
    "7072948.pdf": {
        "source_file": "7072948.pdf",
        "received_date": "2026-05-20",
        "property_hint": "",
        "notes": "Scanned or low-text invoice; property could not be determined from intake email.",
    },
}


def _pdf(name: str) -> Path:
    return INVOICES_DIR / name


# ---------------------------------------------------------------------------
# Golden-path extraction tests
# ---------------------------------------------------------------------------

class TestNode1GoldenPath:
    def test_aws_extraction_matches_fixture(self, node1):
        result = node1(_pdf("AmazonWebServices.pdf"), MANIFEST_ROWS["AmazonWebServices.pdf"])
        expected = load_expected_extraction("aws")

        assert result.invoice_number == expected.invoice_number
        assert result.total_amount_usd == pytest.approx(expected.total_amount_usd, abs=0.01)
        assert result.currency_detected == "USD"
        assert result.language_detected == "en"
        assert result.inferred_service_category == "software"
        assert result.extraction_confidence == "high"
        assert result.low_text_pdf is False

    def test_azure_interior_extraction_matches_fixture(self, node1):
        result = node1(_pdf("AzureInterior.pdf"), MANIFEST_ROWS["AzureInterior.pdf"])
        expected = load_expected_extraction("azure_interior")

        assert result.invoice_number == expected.invoice_number
        assert result.total_amount_usd == pytest.approx(expected.total_amount_usd, abs=0.01)
        assert result.currency_detected == "USD"
        # Both GPT-4o and Gemini Flash independently infer building_maintenance
        # based on vendor name and manifest context ("minor maintenance")
        assert result.inferred_service_category == "building_maintenance"
        assert result.extraction_confidence == "high"

    def test_greenscape_extraction_no_property(self, node1):
        result = node1(
            _pdf("GreenScape_Missing_Property_GS_55244.pdf"),
            MANIFEST_ROWS["GreenScape_Missing_Property_GS_55244.pdf"],
        )
        expected = load_expected_extraction("greenscape")

        assert result.invoice_number == expected.invoice_number
        assert result.total_amount_usd == pytest.approx(expected.total_amount_usd, abs=0.01)
        assert result.property_name is None
        assert result.inferred_service_category == "landscaping"

    def test_sbs_duplicate_extraction(self, node1):
        result = node1(
            _pdf("SBS_Duplicate_2024_Q4_0789.pdf"),
            MANIFEST_ROWS["SBS_Duplicate_2024_Q4_0789.pdf"],
        )
        expected = load_expected_extraction("sbs_duplicate")

        assert result.invoice_number == expected.invoice_number
        assert result.total_amount_usd == pytest.approx(expected.total_amount_usd, abs=0.01)
        assert result.inferred_service_category == "building_maintenance"


# ---------------------------------------------------------------------------
# Scanned / low-text PDF test
# ---------------------------------------------------------------------------

class TestNode1ScannedPDF:
    def test_7072948_flagged_as_low_text(self, node1):
        """The scanned invoice has no extractable text; should be flagged."""
        result = node1(_pdf("7072948.pdf"), MANIFEST_ROWS["7072948.pdf"])

        assert result.low_text_pdf is True
        assert result.extraction_confidence in ("low", "medium")

    def test_7072948_returns_valid_extraction_result(self, node1):
        """Even for unreadable PDFs, the function must return a valid schema object."""
        result = node1(_pdf("7072948.pdf"), MANIFEST_ROWS["7072948.pdf"])
        assert isinstance(result, ExtractionResult)
        assert result.source_file == "7072948.pdf"
