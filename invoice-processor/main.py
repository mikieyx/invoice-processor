"""Invoice Processor — main orchestration loop.

Usage:
    python main.py

Processes every invoice listed in invoice_intake_manifest.csv:
  1. Node 1: Extract fields from the PDF (LLM via OpenRouter)
  2. Node 2: Apply HOA decision rules (pure Python)
  3. Append result row to output/results.csv
  4. Update output/duplicate_log.csv

Output files are created in the output/ directory.
"""

from __future__ import annotations

import sys
from pathlib import Path

import config
from nodes.node1_extraction import extract as node1_extract
from nodes.node2_rules import evaluate as node2_evaluate
from utils.csv_utils import append_result, load_budgets, load_manifest, load_vendor_registry
from utils.duplicate_log import append_entry, load_log


def main() -> None:
    print("=" * 60)
    print("HOA Invoice Processor")
    print("=" * 60)

    # ------------------------------------------------------------------
    # Load reference data once at startup
    # ------------------------------------------------------------------
    vendor_registry = load_vendor_registry()
    budgets = load_budgets()
    manifest = load_manifest()
    duplicate_log = load_log()

    print(f"Loaded {len(vendor_registry)} vendors, {len(budgets)} budget rows.")
    print(f"Duplicate log has {len(duplicate_log)} existing entries.")
    print(f"Processing {len(manifest)} invoices from manifest...\n")

    # ------------------------------------------------------------------
    # Ensure output directory exists and clear previous results
    # ------------------------------------------------------------------
    config.OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    if config.RESULTS_PATH.exists():
        config.RESULTS_PATH.unlink()
        print("Cleared previous results.csv.\n")

    # ------------------------------------------------------------------
    # Per-invoice pipeline
    # ------------------------------------------------------------------
    counts: dict[str, int] = {"approve": 0, "needs_review": 0, "reject": 0}

    for i, row in enumerate(manifest, start=1):
        source_file: str = row["source_file"]
        pdf_path: Path = config.INVOICES_DIR / source_file

        print(f"[{i}/{len(manifest)}] {source_file}")

        if not pdf_path.exists():
            print(f"  WARNING: PDF not found at {pdf_path} — skipping.\n")
            continue

        # ---- Node 1: extract fields ----
        print("  Node 1: extracting fields...")
        extraction = node1_extract(pdf_path, row)
        print(
            f"  → vendor={extraction.vendor_name!r}, "
            f"amount={extraction.total_amount_usd}, "
            f"confidence={extraction.extraction_confidence}"
        )

        # ---- Node 2: apply rules ----
        print("  Node 2: applying rules...")
        record = node2_evaluate(extraction, vendor_registry, budgets, duplicate_log)
        print(
            f"  → status={record.status.upper()}, "
            f"board_approval={record.requires_board_approval}, "
            f"flags={record.flags}"
        )

        # ---- Persist output ----
        append_result(record)
        counts[record.status] += 1

        # ---- Update duplicate log (only if invoice number was extracted) ----
        if record.vendor_name and record.invoice_number:
            key = (record.vendor_name, record.invoice_number)
            if key not in duplicate_log:
                append_entry(
                    vendor_name=record.vendor_name,
                    invoice_number=record.invoice_number,
                    source_file=source_file,
                    processed_date=config.REFERENCE_DATE,
                )
                duplicate_log.add(key)

        print()

    # ------------------------------------------------------------------
    # Summary
    # ------------------------------------------------------------------
    total = sum(counts.values())
    print("=" * 60)
    print(f"Done. {total} invoices processed.")
    print(f"  APPROVE      : {counts['approve']}")
    print(f"  NEEDS_REVIEW : {counts['needs_review']}")
    print(f"  REJECT       : {counts['reject']}")
    print(f"\nResults written to : {config.RESULTS_PATH}")
    print(f"Duplicate log      : {config.DUPLICATE_LOG_PATH}")
    print("=" * 60)


if __name__ == "__main__":
    main()
