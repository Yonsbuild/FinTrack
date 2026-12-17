"""Generate the synthetic example exports in forecast_tool/static/examples/.

All accounts, IDs and amounts are fictitious. Expected totals for these files
are worked by hand in docs/CALCULATIONS.md and asserted in tests/test_examples.py.

Run:  python scripts/make_examples.py
"""

from __future__ import annotations

import csv
import sys
from datetime import date
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from forecast_tool.schema import REQUIRED_COLUMNS  # noqa: E402

OUT = ROOT / "forecast_tool" / "static" / "examples"

# (account, record_type, category, date, amount, status)
SIS = [
    # ACCT-1001 payment plan, paid on time
    ("ACCT-1001", "CHARGE", "TUITION", "2026-08-10", "9600.00", "POSTED"),
    ("ACCT-1001", "CHARGE", "FEE", "2026-08-10", "400.00", "POSTED"),
    ("ACCT-1001", "DISCOUNT", "INSTITUTIONAL_AWARD", "2026-08-10", "2000.00", "POSTED"),
    # ACCT-1002 external aid
    ("ACCT-1002", "CHARGE", "TUITION", "2026-08-10", "9600.00", "POSTED"),
    ("ACCT-1002", "CHARGE", "FEE", "2026-08-10", "400.00", "POSTED"),
    ("ACCT-1002", "RECEIPT", "STUDENT_PAYMENT", "2026-09-01", "1000.00", "POSTED"),
    # ACCT-1003 sponsor
    ("ACCT-1003", "CHARGE", "TUITION", "2026-08-10", "9600.00", "POSTED"),
    ("ACCT-1003", "CHARGE", "FEE", "2026-08-10", "400.00", "POSTED"),
    ("ACCT-1003", "DISCOUNT", "TUITION_WAIVER", "2026-08-10", "1500.00", "POSTED"),
    # ACCT-1004 fully paid with a refund
    ("ACCT-1004", "CHARGE", "TUITION", "2026-08-10", "9600.00", "POSTED"),
    ("ACCT-1004", "CHARGE", "FEE", "2026-08-10", "400.00", "POSTED"),
    ("ACCT-1004", "REFUND", "STUDENT_REFUND", "2026-09-10", "500.00", "POSTED"),
    # ACCT-1005 part-time, ends in credit
    ("ACCT-1005", "CHARGE", "TUITION", "2026-08-10", "4800.00", "POSTED"),
    ("ACCT-1005", "CHARGE", "FEE", "2026-08-10", "200.00", "POSTED"),
    # ACCT-1006 over-scheduled payment plan
    ("ACCT-1006", "CHARGE", "TUITION", "2026-08-10", "9600.00", "POSTED"),
    ("ACCT-1006", "CHARGE", "FEE", "2026-08-10", "400.00", "POSTED"),
    ("ACCT-1006", "DISCOUNT", "INSTITUTIONAL_AWARD", "2026-08-10", "4000.00", "POSTED"),
    # ACCT-1007 cashier payment also present in the portal export
    ("ACCT-1007", "CHARGE", "TUITION", "2026-08-10", "9600.00", "POSTED"),
    ("ACCT-1007", "CHARGE", "FEE", "2026-08-10", "400.00", "POSTED"),
    ("ACCT-1007", "RECEIPT", "STUDENT_PAYMENT", "2026-09-30", "2500.00", "POSTED"),
    # ACCT-1008 no schedule; a voided payment
    ("ACCT-1008", "CHARGE", "TUITION", "2026-08-10", "9600.00", "POSTED"),
    ("ACCT-1008", "CHARGE", "FEE", "2026-08-10", "400.00", "POSTED"),
    ("ACCT-1008", "RECEIPT", "STUDENT_PAYMENT", "2026-09-05", "3000.00", "VOID"),
    ("ACCT-1008", "RECEIPT", "STUDENT_PAYMENT", "2026-09-06", "3000.00", "POSTED"),
    # ACCT-1009 award that also appears as external aid cash
    ("ACCT-1009", "CHARGE", "TUITION", "2026-08-10", "9600.00", "POSTED"),
    ("ACCT-1009", "CHARGE", "FEE", "2026-08-10", "400.00", "POSTED"),
    ("ACCT-1009", "DISCOUNT", "INSTITUTIONAL_AWARD", "2026-08-10", "2500.00", "POSTED"),
    # ACCT-1010 aid partly returned
    ("ACCT-1010", "CHARGE", "TUITION", "2026-08-10", "9600.00", "POSTED"),
    ("ACCT-1010", "CHARGE", "FEE", "2026-08-10", "400.00", "POSTED"),
]

PORTAL = [
    ("ACCT-1001", "EXPECTED_PAYMENT", "PAYMENT_PLAN", "2026-09-15", "2000.00", "SCHEDULED"),
    ("ACCT-1001", "EXPECTED_PAYMENT", "PAYMENT_PLAN", "2026-10-30", "2000.00", "SCHEDULED"),
    ("ACCT-1001", "EXPECTED_PAYMENT", "PAYMENT_PLAN", "2026-11-30", "2000.00", "SCHEDULED"),
    ("ACCT-1001", "EXPECTED_PAYMENT", "PAYMENT_PLAN", "2026-12-30", "2000.00", "SCHEDULED"),
    ("ACCT-1001", "RECEIPT", "STUDENT_PAYMENT", "2026-09-14", "2000.00", "POSTED"),
    ("ACCT-1004", "RECEIPT", "STUDENT_PAYMENT", "2026-08-20", "4500.00", "POSTED"),
    ("ACCT-1006", "RECEIPT", "STUDENT_PAYMENT", "2026-09-15", "1500.00", "POSTED"),
    ("ACCT-1006", "EXPECTED_PAYMENT", "PAYMENT_PLAN", "2026-11-15", "1500.00", "SCHEDULED"),
    ("ACCT-1006", "EXPECTED_PAYMENT", "PAYMENT_PLAN", "2026-12-15", "1500.00", "SCHEDULED"),
    ("ACCT-1006", "EXPECTED_PAYMENT", "PAYMENT_PLAN", "2027-01-15", "1500.00", "SCHEDULED"),
    ("ACCT-1006", "EXPECTED_PAYMENT", "PAYMENT_PLAN", "2027-02-15", "1500.00", "SCHEDULED"),
    ("ACCT-1006", "EXPECTED_PAYMENT", "PAYMENT_PLAN", "2027-03-15", "1500.00", "SCHEDULED"),
    ("ACCT-1007", "RECEIPT", "STUDENT_PAYMENT", "2026-09-30", "2500.00", "POSTED"),
    ("ACCT-1007", "EXPECTED_PAYMENT", "PAYMENT_PLAN", "2026-10-01", "2500.00", "SCHEDULED"),
    ("ACCT-1007", "EXPECTED_PAYMENT", "PAYMENT_PLAN", "2026-11-01", "2500.00", "SCHEDULED"),
    ("ACCT-1008", "EXPECTED_PAYMENT", "PAYMENT_PLAN", "2026-10-20", "7000.00", "CANCELLED"),
    ("ACCT-1008", "RECEIPT", "STUDENT_PAYMENT", "2026-10-20", "1000.00", "POSTED"),
    ("ACCT-1009", "EXPECTED_PAYMENT", "PAYMENT_PLAN", "2027-02-01", "2500.00", "SCHEDULED"),
    ("ACCT-1010", "EXPECTED_PAYMENT", "PAYMENT_PLAN", "2026-10-31", "2000.00", "SCHEDULED"),
    ("ACCT-1010", "EXPECTED_PAYMENT", "PAYMENT_PLAN", "2026-11-30", "2000.00", "SCHEDULED"),
]

FINAID = [
    ("ACCT-1002", "RECEIPT", "EXTERNAL_AID", "2026-08-28", "3500.00", "POSTED"),
    ("ACCT-1002", "EXPECTED_PAYMENT", "EXTERNAL_AID", "2027-01-20", "3500.00", "SCHEDULED"),
    ("ACCT-1002", "EXPECTED_PAYMENT", "EXTERNAL_AID", "2027-07-15", "1000.00", "SCHEDULED"),
    ("ACCT-1003", "EXPECTED_PAYMENT", "THIRD_PARTY_SPONSOR", "2026-11-20", "8500.00", "SCHEDULED"),
    ("ACCT-1004", "RECEIPT", "EXTERNAL_AID", "2026-08-28", "6000.00", "POSTED"),
    ("ACCT-1005", "RECEIPT", "EXTERNAL_AID", "2026-08-28", "5600.00", "POSTED"),
    ("ACCT-1009", "RECEIPT", "EXTERNAL_AID", "2026-08-28", "2500.00", "POSTED"),
    ("ACCT-1009", "EXPECTED_PAYMENT", "EXTERNAL_AID", "2026-12-10", "2500.00", "SCHEDULED"),
    ("ACCT-1010", "RECEIPT", "EXTERNAL_AID", "2026-08-28", "7000.00", "POSTED"),
    ("ACCT-1010", "REFUND", "AID_RETURN", "2026-10-05", "1000.00", "POSTED"),
    ("ACCT-1011", "EXPECTED_PAYMENT", "EXTERNAL_AID", "2026-11-05", "1200.00", "SCHEDULED"),
]


def rows(source: str, prefix: str, data: list[tuple]) -> list[list[str]]:
    return [[source, f"{prefix}-{i:06d}", *rec] for i, rec in enumerate(data, start=101)]


def write_csv(path: Path, body: list[list[str]]) -> None:
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(REQUIRED_COLUMNS)
        w.writerows(body)


def write_xlsx(path: Path, body: list[list[str]]) -> None:
    from openpyxl import Workbook

    wb = Workbook()
    ws = wb.active
    ws.title = "Export"
    ws.append(list(REQUIRED_COLUMNS))
    for r in body:
        # Like a real spreadsheet export: real date cells and numeric amounts.
        ws.append([r[0], r[1], r[2], r[3], r[4], date.fromisoformat(r[5]), float(Decimal(r[6])), r[7]])
    for cell in ws["F"][1:]:
        cell.number_format = "yyyy-mm-dd"
    for cell in ws["G"][1:]:
        cell.number_format = "#,##0.00"
    # Fixed metadata so the file is byte-stable across runs.
    from datetime import datetime

    wb.properties.creator = "synthetic"
    wb.properties.created = datetime(2026, 10, 15)
    wb.properties.modified = datetime(2026, 10, 15)
    wb.save(path)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    write_csv(OUT / "sis_ledger_export.csv", rows("SIS", "SIS", SIS))
    portal = rows("PAYPORTAL", "PP", PORTAL)
    portal.insert(5, list(portal[4]))  # an exact repeated row, as exports sometimes contain
    write_xlsx(OUT / "payment_portal_export.xlsx", portal)
    write_csv(OUT / "financial_aid_schedule.csv", rows("FINAID", "FA", FINAID))
    print(f"wrote examples to {OUT}")


if __name__ == "__main__":
    main()
