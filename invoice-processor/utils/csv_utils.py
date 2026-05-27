"""Load reference CSVs and write output rows."""

from __future__ import annotations

import csv
from pathlib import Path
from typing import Any

import config


# ---------------------------------------------------------------------------
# Reference data loaders
# ---------------------------------------------------------------------------

def load_vendor_registry() -> dict[str, dict]:
    """Return a dict keyed by vendor_name.

    Shape:
        {
          "Amazon Web Services": {
              "approved_categories": ["software"],
              "default_gl_code": "6500"
          },
          ...
        }
    """
    registry: dict[str, dict] = {}
    with open(config.VENDOR_REGISTRY_PATH, newline="") as f:
        for row in csv.DictReader(f):
            categories = [c.strip() for c in row["approved_categories"].split(";")]
            registry[row["vendor_name"].strip()] = {
                "approved_categories": categories,
                "default_gl_code": row["default_gl_code"].strip(),
            }
    return registry


def load_budgets() -> dict[tuple[str, str], float]:
    """Return a dict keyed by (property, service_category) → monthly_budget_usd."""
    budgets: dict[tuple[str, str], float] = {}
    with open(config.BUDGETS_PATH, newline="") as f:
        for row in csv.DictReader(f):
            key = (row["property"].strip(), row["service_category"].strip())
            budgets[key] = float(row["monthly_budget_usd"])
    return budgets


def load_manifest() -> list[dict[str, str]]:
    """Return the intake manifest as a list of dicts."""
    with open(config.MANIFEST_PATH, newline="") as f:
        return list(csv.DictReader(f))


# ---------------------------------------------------------------------------
# Output writer
# ---------------------------------------------------------------------------

RESULT_FIELDS = [
    "source_file",
    "vendor_name",
    "invoice_number",
    "invoice_date",
    "due_date",
    "property",
    "service_category",
    "gl_code",
    "total_amount_usd",
    "status",
    "requires_board_approval",
    "flags",
    "notes",
]


def append_result(record: Any, path: Path | None = None) -> None:
    """Append one InvoiceRecord row to results.csv, creating the file if needed."""
    out_path = path or config.RESULTS_PATH
    out_path.parent.mkdir(parents=True, exist_ok=True)
    write_header = not out_path.exists()

    with open(out_path, "a", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=RESULT_FIELDS)
        if write_header:
            writer.writeheader()
        data = record.model_dump()
        data["flags"] = "|".join(data["flags"])  # flatten list to pipe-separated string
        writer.writerow(data)
