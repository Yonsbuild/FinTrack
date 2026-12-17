"""The canonical input schema (v0.1).

Every uploaded CSV/XLSX must already be in this shape: one header row with
these column names, one transaction per row. Mapping a source system's native
export into this shape is a manual step in v0.1; the tool does not guess.
"""

from __future__ import annotations

REQUIRED_COLUMNS: tuple[str, ...] = (
    "source_system",
    "transaction_id",
    "account_ref",
    "record_type",
    "category",
    "date",
    "amount",
    "status",
)

COLUMN_HELP: dict[str, str] = {
    "source_system": "Short code of the exporting system, e.g. SIS or PAYPORTAL.",
    "transaction_id": "ID unique within source_system. Same ID + same values = harmless repeat; same ID + different values = conflict (rejected).",
    "account_ref": "Opaque, pseudonymous account key used only to match payments to balances. Never shown in the report. Synthetic values only in v0.1.",
    "record_type": "CHARGE, DISCOUNT, RECEIPT, REFUND or EXPECTED_PAYMENT.",
    "category": "Must be allowed for the record_type (see table).",
    "date": "ISO date YYYY-MM-DD. Posting date for posted records; due date for EXPECTED_PAYMENT.",
    "amount": "Positive decimal, at most 2 places, no symbols or commas. The record_type sets the direction.",
    "status": "POSTED/VOID for posted records; SCHEDULED/CANCELLED for EXPECTED_PAYMENT.",
}

POSTED_STATUSES = ("POSTED", "VOID")
EXPECTED_STATUSES = ("SCHEDULED", "CANCELLED")

# record_type -> (allowed categories, allowed statuses, meaning)
RECORD_TYPES: dict[str, dict] = {
    "CHARGE": {
        "categories": ("TUITION", "FEE"),
        "statuses": POSTED_STATUSES,
        "meaning": "Posted tuition or fee billed to the account. Increases the balance.",
    },
    "DISCOUNT": {
        "categories": ("INSTITUTIONAL_AWARD", "TUITION_WAIVER"),
        "statuses": POSTED_STATUSES,
        "meaning": "Institutional award or waiver that reduces billed tuition. Not cash.",
    },
    "RECEIPT": {
        "categories": ("STUDENT_PAYMENT", "EXTERNAL_AID", "THIRD_PARTY_SPONSOR"),
        "statuses": POSTED_STATUSES,
        "meaning": "Cash received from the student or an external aid/grant/sponsor source. Reduces the balance.",
    },
    "REFUND": {
        "categories": ("STUDENT_REFUND", "AID_RETURN"),
        "statuses": POSTED_STATUSES,
        "meaning": "Cash paid back out to the student or returned to an aid source. Increases the balance.",
    },
    "EXPECTED_PAYMENT": {
        "categories": ("PAYMENT_PLAN", "EXTERNAL_AID", "THIRD_PARTY_SPONSOR"),
        "statuses": EXPECTED_STATUSES,
        "meaning": "A scheduled future payment (installment, aid disbursement, sponsor). Not cash until posted as a RECEIPT.",
    },
}

POSTED_TYPES = ("CHARGE", "DISCOUNT", "RECEIPT", "REFUND")
MAX_ID_LENGTH = 64
MAX_ROWS_PER_FILE = 100_000
