"""Read and write the duplicate detection log (output/duplicate_log.csv)."""

from __future__ import annotations

import csv
from pathlib import Path

import config

_FIELDS = ["vendor_name", "invoice_number", "source_file", "processed_date"]


def load_log(path: Path | None = None) -> set[tuple[str, str]]:
    """Return the set of (vendor_name, invoice_number) pairs already processed."""
    log_path = path or config.DUPLICATE_LOG_PATH
    if not log_path.exists():
        return set()

    seen: set[tuple[str, str]] = set()
    with open(log_path, newline="") as f:
        for row in csv.DictReader(f):
            vendor = row.get("vendor_name", "").strip()
            number = row.get("invoice_number", "").strip()
            if vendor and number:
                seen.add((vendor, number))
    return seen


def append_entry(
    vendor_name: str,
    invoice_number: str,
    source_file: str,
    processed_date: str,
    path: Path | None = None,
) -> None:
    """Append one entry to the duplicate log."""
    log_path = path or config.DUPLICATE_LOG_PATH
    log_path.parent.mkdir(parents=True, exist_ok=True)
    write_header = not log_path.exists()

    with open(log_path, "a", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=_FIELDS)
        if write_header:
            writer.writeheader()
        writer.writerow(
            {
                "vendor_name": vendor_name,
                "invoice_number": invoice_number,
                "source_file": source_file,
                "processed_date": processed_date,
            }
        )
