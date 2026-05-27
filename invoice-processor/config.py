import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
BASE_DIR = Path(__file__).parent
DATA_DIR = BASE_DIR.parent  # sample-data/ lives one level up
INVOICES_DIR = DATA_DIR / "invoices"
OUTPUT_DIR = BASE_DIR / "output"

VENDOR_REGISTRY_PATH = DATA_DIR / "vendor_registry.csv"
BUDGETS_PATH = DATA_DIR / "property_budgets.csv"
MANIFEST_PATH = DATA_DIR / "invoice_intake_manifest.csv"
DUPLICATE_LOG_PATH = OUTPUT_DIR / "duplicate_log.csv"
RESULTS_PATH = OUTPUT_DIR / "results.csv"

# ---------------------------------------------------------------------------
# OpenRouter (OpenAI-compatible)
# ---------------------------------------------------------------------------
OPENROUTER_API_KEY: str = os.environ.get("OPENROUTER_API_KEY", "")
OPENROUTER_BASE_URL: str = "https://openrouter.ai/api/v1"

# Model to use for Node 1 extraction (must support vision + JSON output)
EXTRACTION_MODEL: str = os.environ.get("EXTRACTION_MODEL", "openai/gpt-4o")

# ---------------------------------------------------------------------------
# Business rule thresholds
# ---------------------------------------------------------------------------
BOARD_APPROVAL_THRESHOLD: float = 2500.00

# Minimum fuzzy-match score (0–100) to accept a vendor name as matching
VENDOR_FUZZY_MATCH_THRESHOLD: int = 85

# ---------------------------------------------------------------------------
# Reference date (per hoa_invoice_rules.md)
# ---------------------------------------------------------------------------
REFERENCE_DATE: str = "2026-05-23"
