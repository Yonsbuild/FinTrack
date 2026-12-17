import io
from datetime import date, datetime
from decimal import Decimal

from openpyxl import Workbook

from forecast_tool.ingest import MAX_ERRORS_PER_FILE, ingest, read_upload

HEADER = "source_system,transaction_id,account_ref,record_type,category,date,amount,status\n"


def csv_bytes(*rows, header=HEADER):
    return (header + "".join(r + "\n" for r in rows)).encode("utf-8")


GOOD = "SIS,1,A,CHARGE,TUITION,2026-08-10,1000.00,POSTED"


def xlsx_bytes(rows):
    wb = Workbook()
    ws = wb.active
    for r in rows:
        ws.append(r)
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def errors_of(result):
    return [str(e) for e in result.errors]


def test_valid_csv():
    r = read_upload("a.csv", csv_bytes(GOOD, "SIS,2,A,receipt,student_payment,2026-08-11,10,posted"))
    assert r.ok and r.rows_read == 2 and len(r.records) == 2
    assert r.records[1].record_type == "RECEIPT" and r.records[1].amount == Decimal("10.00")


def test_utf8_bom_blank_rows_column_order_and_extra_columns():
    header = "\ufeffamount,status,date,category,record_type,account_ref,transaction_id,source_system,notes\n"
    data = (header + "5.00,POSTED,2026-08-10,FEE,CHARGE,A,9,SIS,hello\n\n,,,,,,,,\n").encode("utf-8")
    r = read_upload("a.csv", data)
    assert r.ok and len(r.records) == 1 and r.ignored_columns == ["notes"]


def test_missing_and_duplicate_columns_rejected():
    r = read_upload("a.csv", b"source_system,transaction_id\nSIS,1\n")
    assert not r.ok and "missing required column(s): account_ref" in errors_of(r)[0]
    r = read_upload("b.csv", csv_bytes(GOOD, header=HEADER.strip() + ",amount\n"))
    assert not r.ok and "duplicate column(s): amount" in " ".join(errors_of(r))


def test_empty_header_only_non_utf8_and_wrong_extension():
    assert "file is empty" in errors_of(read_upload("a.csv", b""))[0]
    assert "no data rows" in errors_of(read_upload("a.csv", HEADER.encode()))[0]
    assert "UTF-8" in errors_of(read_upload("a.csv", HEADER.encode() + "SIS,1,Jos\xe9".encode("latin-1")))[0]
    assert "unsupported file type" in errors_of(read_upload("a.txt", b"x"))[0]
    assert "xlsx" in errors_of(read_upload("a.xlsx", b"not a zip"))[0]


def test_row_errors_are_actionable_and_reject_whole_file():
    r = read_upload("a.csv", csv_bytes(
        GOOD,
        "SIS,2,A,CHARGE,AWARD,2026-08-10,1.00,POSTED",       # category not allowed
        "SIS,3,A,EXPECTED_PAYMENT,PAYMENT_PLAN,2026-08-10,1.00,POSTED",  # status not allowed
        "SIS,4,A,BOGUS,TUITION,2026-08-10,1.00,POSTED",        # record type
        "SIS,5,A,CHARGE,TUITION,08/10/2026,1.00,POSTED",       # date format
        "SIS,6,A,REFUND,STUDENT_REFUND,2026-08-10,-1.00,POSTED",  # negative
        ",7,,CHARGE,TUITION,2026-02-30,1.00,POSTED",           # missing ids, bad date
    ))
    assert not r.ok and r.records == []
    msgs = errors_of(r)
    joined = "\n".join(msgs)
    assert "a.csv, row 3, column 'category': 'AWARD' is not allowed for CHARGE; use one of TUITION, FEE" in joined
    assert "row 4, column 'status': 'POSTED' is not allowed for EXPECTED_PAYMENT" in joined
    assert "row 5, column 'record_type'" in joined
    assert "row 6, column 'date': date '08/10/2026' is not a valid ISO date" in joined
    assert "row 7, column 'amount'" in joined and "negative" in joined
    assert "row 8, column 'source_system': source_system is required" in joined
    assert "row 8, column 'account_ref'" in joined
    assert "row 8, column 'date'" in joined


def test_id_length_limit():
    r = read_upload("a.csv", csv_bytes("SIS," + "X" * 65 + ",A,CHARGE,TUITION,2026-08-10,1.00,POSTED"))
    assert not r.ok and "longer than 64" in errors_of(r)[0]


def test_error_list_is_capped_but_counted():
    rows = [f"SIS,{i},A,CHARGE,TUITION,bad,1.00,POSTED" for i in range(80)]
    r = read_upload("a.csv", csv_bytes(*rows))
    assert r.error_count == 80 and len(r.errors) == MAX_ERRORS_PER_FILE


def test_identical_repeat_ignored_conflict_rejected_within_file():
    r = read_upload("a.csv", csv_bytes(GOOD, GOOD, "SIS,1,A,CHARGE,TUITION,2026-08-10,1000,POSTED"))
    assert r.ok and len(r.records) == 1 and r.duplicates_ignored == 2  # 1000 == 1000.00
    r = read_upload("a.csv", csv_bytes(GOOD, "SIS,1,A,CHARGE,TUITION,2026-08-10,1200.00,POSTED"))
    assert not r.ok
    assert "conflicting duplicate: transaction_id '1' from source 'SIS'" in errors_of(r)[0]
    assert "amount 1000.00 vs 1200.00" in errors_of(r)[0]


def test_same_id_in_different_source_systems_is_not_a_duplicate():
    r = ingest([("a.csv", csv_bytes(GOOD, "FINAID,1,A,CHARGE,TUITION,2026-08-10,1000.00,POSTED"))])
    assert r.ok and len(r.records) == 2


def test_cross_file_repeats_and_conflicts():
    once = ingest([("a.csv", csv_bytes(GOOD))])
    twice = ingest([("a.csv", csv_bytes(GOOD)), ("copy.csv", csv_bytes(GOOD))])
    assert twice.ok and twice.duplicates_ignored == 1 and twice.records == once.records
    assert [f.unique_records for f in twice.files] == [1, 0]
    bad = ingest([("a.csv", csv_bytes(GOOD)), ("b.csv", csv_bytes("SIS,1,A,CHARGE,FEE,2026-08-10,1000.00,POSTED"))])
    assert not bad.ok and len(bad.conflicts) == 1
    assert "category TUITION vs FEE" in str(bad.conflicts[0])


def test_upload_order_does_not_matter():
    a = ("a.csv", csv_bytes(GOOD))
    b = ("b.csv", csv_bytes("SIS,2,A,RECEIPT,STUDENT_PAYMENT,2026-08-11,10,POSTED"))
    assert ingest([a, b]).records == ingest([b, a]).records


def test_xlsx_with_typed_cells():
    header = ["source_system", "transaction_id", "account_ref", "record_type", "category", "date", "amount", "status"]
    r = read_upload("a.xlsx", xlsx_bytes([
        header,
        ["PP", 101, "A", "RECEIPT", "STUDENT_PAYMENT", datetime(2026, 9, 1), 1250.5, "POSTED"],
        ["PP", "102", "A", "CHARGE", "TUITION", "2026-09-02", 99, "POSTED"],
        [None] * 8,
    ]))
    assert r.ok, errors_of(r)
    assert r.records[0].transaction_id == "101" and r.records[0].date == date(2026, 9, 1)
    assert r.records[0].amount == Decimal("1250.50") and r.records[1].amount == Decimal("99.00")


def test_xlsx_rejects_datetime_with_time_and_float_noise():
    header = ["source_system", "transaction_id", "account_ref", "record_type", "category", "date", "amount", "status"]
    r = read_upload("a.xlsx", xlsx_bytes([
        header,
        ["PP", "1", "A", "CHARGE", "TUITION", datetime(2026, 9, 1, 13, 5), 10, "POSTED"],
        ["PP", "2", "A", "CHARGE", "TUITION", "2026-09-01", 10.005, "POSTED"],
    ]))
    msgs = "\n".join(errors_of(r))
    assert "time component" in msgs and "at most 2 decimal places" in msgs
