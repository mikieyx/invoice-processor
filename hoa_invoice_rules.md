# HOA Invoice Review Rules

For this exercise, assume today is:

`2026-05-23`

The HOA management company processes invoices for three properties:

- `Cedar Ridge HOA`
- `Lakeview Villas HOA`
- `Parkside Commons HOA`

## Decision Rules

Reject an invoice if:

- The vendor is not in `vendor_registry.csv`.
- The invoice appears to be a duplicate of another invoice already in the batch.
- The total amount is negative or cannot be parsed.

Mark an invoice as `needs_review` if:

- The property cannot be determined confidently.
- The invoice number is missing.
- The due date is missing.
- The vendor is in the registry but not approved for the inferred service category.
- The invoice amount is greater than the monthly budget for that property and category.
- The invoice amount is greater than or equal to `$2,500`.
- The service category is `capital_repair`.
- The invoice is in a foreign language or foreign currency and the amount cannot be confidently normalized to USD.
- The PDF has little or no extractable text and key fields cannot be confidently recovered.

Otherwise, mark the invoice as `approve`.

## Service Category Mapping

Use these categories and GL codes when possible:

| Category | Examples | GL Code |
| --- | --- | --- |
| `landscaping` | mowing, planting, irrigation, tree trimming | `6100` |
| `pool_maintenance` | pool cleaning, chemicals, pump service | `6200` |
| `building_maintenance` | HVAC, electrical, janitorial, general repairs | `6300` |
| `utilities` | electricity, gas, water, waste | `6400` |
| `software` | accounting software, cloud hosting, resident portal | `6500` |
| `capital_repair` | roof, elevator modernization, major structural work | `7100` |
| `unknown` | not enough information | blank |

## Board Approval

Set `requires_board_approval` to `true` when:

- The invoice amount is greater than or equal to `$2,500`.
- The service category is `capital_repair`.
- The invoice exceeds the monthly budget for that property/category.

Otherwise set it to `false`.

## Duplicate Handling

Treat invoices as likely duplicates if they share the same vendor and invoice number, even if file names differ.

For duplicate invoices, one row is enough. If you output both rows, both should be marked `reject` or `needs_review` with a duplicate reason.
