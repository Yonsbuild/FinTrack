# Canonical input schema (v0.1)

Every uploaded file (`.csv` UTF-8, or `.xlsx` first worksheet) must have one header
row containing these eight columns, in any order. Extra columns are ignored (their
contents are never read into the model). Blank rows are skipped.

| Column | Rule |
|---|---|
| `source_system` | Short code of the exporting system (e.g. `SIS`, `PAYPORTAL`, `FINAID`). Required, ≤ 64 chars. |
| `transaction_id` | Unique within `source_system`. Required, ≤ 64 chars. |
| `account_ref` | Opaque, pseudonymous account key used **only** to match scheduled payments to balances. Never written to the report. Synthetic values only in v0.1. |
| `record_type` | `CHARGE`, `DISCOUNT`, `RECEIPT`, `REFUND`, `EXPECTED_PAYMENT` (case-insensitive). |
| `category` | Must be allowed for the record type (table below). |
| `date` | ISO `YYYY-MM-DD` (or an Excel date cell with no time). Posting date for posted records, due date for `EXPECTED_PAYMENT`. |
| `amount` | Positive decimal with at most 2 places: `1234.56`. No sign, currency symbol, thousands separator or exponent. Zero is rejected. |
| `status` | `POSTED`/`VOID` for posted types; `SCHEDULED`/`CANCELLED` for `EXPECTED_PAYMENT`. |

| record_type | Categories | Effect on account balance | Cash? |
|---|---|---|---|
| `CHARGE` | `TUITION`, `FEE` | + increases | no |
| `DISCOUNT` | `INSTITUTIONAL_AWARD`, `TUITION_WAIVER` | − reduces billed tuition | **never** |
| `RECEIPT` | `STUDENT_PAYMENT`, `EXTERNAL_AID`, `THIRD_PARTY_SPONSOR` | − reduces | yes, in |
| `REFUND` | `STUDENT_REFUND`, `AID_RETURN` | + increases | yes, out |
| `EXPECTED_PAYMENT` | `PAYMENT_PLAN`, `EXTERNAL_AID`, `THIRD_PARTY_SPONSOR` | none until posted as a `RECEIPT` | forecast only |

## Sign convention

All amounts are positive. Direction comes only from `record_type`. A negative amount
is rejected with a message pointing to `REFUND`. Institutional awards cannot be
recorded as cash (`RECEIPT` has no award category) and external aid cannot be
recorded as a discount, so one award cannot be both by construction; a discount and
an external-aid receipt of the same amount on one account are still flagged.

## Duplicates

* Identity is `(source_system, transaction_id)` across **all** uploaded files.
* Same identity, identical values (amounts compared as decimals, so `1000` = `1000.00`):
  ignored and counted ("exact repeats ignored"). Uploading the same file twice changes nothing.
* Same identity, different values: **conflict**. The forecast is blocked and the
  message names both file/row locations and the differing fields.
* Records from *different* source systems with the same account, type, category,
  date and amount may be the same real transaction, but there is no shared key to
  prove it. They are **kept** and flagged as "possible cross-source duplicates" with
  the potential overstatement.

## Rejection policy

Any invalid row rejects its whole file and no forecast is produced. Nothing is
silently corrected, truncated or partially imported. Errors list file, row, column
and the fix (up to 50 per file shown, with the total count).

## Mapping real exports

v0.1 does not auto-detect source formats. Map each system's export to these columns
manually (e.g. in a spreadsheet) and download `/template.csv` as a starting point.
Real student or institutional data must not be used with v0.1.
