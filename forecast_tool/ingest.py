"""Read uploaded CSV/XLSX files and validate them against the canonical schema.

Policy:

* A file with any invalid row is rejected as a whole; nothing is silently
  adjusted or dropped. Error messages name the file, row, column and fix.
* Records are keyed by (source_system, transaction_id) across *all* files.
  An exact repeat of a record is ignored and counted. The same key with
  different values is a conflict and blocks the forecast.
* Nothing read here is logged or written to disk.
"""

from __future__ import annotations

import csv
import io
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal

from .money import AmountError, parse_amount
from .schema import MAX_ID_LENGTH, MAX_ROWS_PER_FILE, RECORD_TYPES, REQUIRED_COLUMNS

MAX_ERRORS_PER_FILE = 50


@dataclass(frozen=True)
class Record:
    source_system: str
    transaction_id: str
    account_ref: str
    record_type: str
    category: str
    date: date
    amount: Decimal
    status: str
    # Provenance, used only for on-screen error messages. Not part of identity.
    file_name: str = field(default="", compare=False)
    row_number: int = field(default=0, compare=False)

    @property
    def key(self) -> tuple[str, str]:
        return (self.source_system, self.transaction_id)

    @property
    def content(self) -> tuple:
        return (
            self.account_ref,
            self.record_type,
            self.category,
            self.date,
            self.amount,
            self.status,
        )


@dataclass(frozen=True)
class Issue:
    file_name: str
    message: str
    row_number: int | None = None
    column: str | None = None

    def __str__(self) -> str:
        where = self.file_name
        if self.row_number is not None:
            where += f", row {self.row_number}"
        if self.column:
            where += f", column '{self.column}'"
        return f"{where}: {self.message}"


@dataclass
class FileResult:
    file_name: str
    file_kind: str
    rows_read: int = 0
    records: list[Record] = field(default_factory=list)
    errors: list[Issue] = field(default_factory=list)
    error_count: int = 0
    ignored_columns: list[str] = field(default_factory=list)
    duplicates_ignored: int = 0
    unique_records: int = 0  # records not already supplied by an earlier file

    @property
    def ok(self) -> bool:
        return self.error_count == 0

    def add_error(self, issue: Issue) -> None:
        self.error_count += 1
        if len(self.errors) < MAX_ERRORS_PER_FILE:
            self.errors.append(issue)


@dataclass
class IngestResult:
    files: list[FileResult]
    records: list[Record]
    conflicts: list[Issue]
    duplicates_ignored: int

    @property
    def errors(self) -> list[Issue]:
        out: list[Issue] = []
        for f in self.files:
            out.extend(f.errors)
        out.extend(self.conflicts)
        return out

    @property
    def ok(self) -> bool:
        return all(f.ok for f in self.files) and not self.conflicts


# --------------------------------------------------------------------------
# Reading raw rows
# --------------------------------------------------------------------------


class FileRejected(ValueError):
    pass


def _rows_from_csv(data: bytes) -> tuple[list[str], list[list[object]]]:
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise FileRejected(
            "file is not UTF-8 text; re-save the export as 'CSV UTF-8'"
        ) from exc
    reader = csv.reader(io.StringIO(text, newline=""))
    try:
        rows = list(reader)
    except csv.Error as exc:
        raise FileRejected(f"CSV could not be parsed: {exc}") from exc
    if not rows:
        raise FileRejected("file is empty")
    return rows[0], rows[1:]


def _rows_from_xlsx(data: bytes) -> tuple[list[str], list[list[object]]]:
    # Imported lazily so the engine can be used without openpyxl installed.
    from openpyxl import load_workbook  # uses defusedxml when installed

    try:
        wb = load_workbook(io.BytesIO(data), read_only=True, data_only=True)
    except Exception as exc:  # openpyxl raises many types for bad files
        raise FileRejected(
            "file could not be opened as an .xlsx workbook; re-save it from "
            "Excel as 'Excel Workbook (.xlsx)'"
        ) from exc
    try:
        ws = wb.worksheets[0]
        rows: list[list[object]] = []
        for i, row in enumerate(ws.iter_rows(values_only=True)):
            if i > MAX_ROWS_PER_FILE + 1:
                break
            rows.append(list(row))
    finally:
        wb.close()
    if not rows:
        raise FileRejected("first worksheet is empty")
    header = ["" if v is None else str(v) for v in rows[0]]
    return header, rows[1:]


def _is_blank_row(row: list[object]) -> bool:
    return all(v is None or (isinstance(v, str) and not v.strip()) for v in row)


# --------------------------------------------------------------------------
# Field validation
# --------------------------------------------------------------------------


def _text(value: object) -> str:
    if value is None:
        return ""
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value).strip()


def _parse_date(value: object) -> date:
    if isinstance(value, datetime):
        if value.time() != datetime.min.time():
            raise ValueError(
                f"date '{value}' has a time component; use a plain date YYYY-MM-DD"
            )
        return value.date()
    if isinstance(value, date):
        return value
    text = _text(value)
    if not text:
        raise ValueError("date is required (YYYY-MM-DD)")
    if len(text) != 10:
        raise ValueError(f"date '{text}' is not an ISO date; use YYYY-MM-DD")
    try:
        return date.fromisoformat(text)
    except ValueError as exc:
        raise ValueError(
            f"date '{text}' is not a valid ISO date; use YYYY-MM-DD"
        ) from exc


def _parse_id(value: object, column: str) -> str:
    text = _text(value)
    if not text:
        raise ValueError(f"{column} is required")
    if len(text) > MAX_ID_LENGTH:
        raise ValueError(f"{column} is longer than {MAX_ID_LENGTH} characters")
    if any(ch.isspace() and ch != " " for ch in text) or not text.isprintable():
        raise ValueError(f"{column} contains control characters")
    return text


def _parse_row(
    raw: dict[str, object], file_name: str, row_number: int
) -> tuple[Record | None, list[Issue]]:
    issues: list[Issue] = []

    def fail(column: str, message: str) -> None:
        issues.append(Issue(file_name, message, row_number, column))

    values: dict[str, object] = {}
    for column in ("source_system", "transaction_id", "account_ref"):
        try:
            values[column] = _parse_id(raw.get(column), column)
        except ValueError as exc:
            fail(column, str(exc))

    record_type = _text(raw.get("record_type")).upper()
    spec = RECORD_TYPES.get(record_type)
    if spec is None:
        allowed = ", ".join(RECORD_TYPES)
        shown = _text(raw.get("record_type")) or "(blank)"
        fail("record_type", f"'{shown}' is not a valid record_type; use one of {allowed}")
    else:
        values["record_type"] = record_type
        category = _text(raw.get("category")).upper()
        if category not in spec["categories"]:
            shown = _text(raw.get("category")) or "(blank)"
            fail(
                "category",
                f"'{shown}' is not allowed for {record_type}; use one of "
                + ", ".join(spec["categories"]),
            )
        else:
            values["category"] = category
        status = _text(raw.get("status")).upper()
        if status not in spec["statuses"]:
            shown = _text(raw.get("status")) or "(blank)"
            fail(
                "status",
                f"'{shown}' is not allowed for {record_type}; use one of "
                + ", ".join(spec["statuses"]),
            )
        else:
            values["status"] = status

    try:
        values["date"] = _parse_date(raw.get("date"))
    except ValueError as exc:
        fail("date", str(exc))

    try:
        values["amount"] = parse_amount(raw.get("amount"))
    except AmountError as exc:
        fail("amount", str(exc))

    if issues:
        return None, issues
    return (
        Record(
            source_system=values["source_system"],
            transaction_id=values["transaction_id"],
            account_ref=values["account_ref"],
            record_type=values["record_type"],
            category=values["category"],
            date=values["date"],
            amount=values["amount"],
            status=values["status"],
            file_name=file_name,
            row_number=row_number,
        ),
        [],
    )


# --------------------------------------------------------------------------
# Public API
# --------------------------------------------------------------------------


def read_upload(file_name: str, data: bytes) -> FileResult:
    """Parse and validate one uploaded file. Never raises for bad content."""
    lower = file_name.lower()
    if lower.endswith(".csv"):
        kind = "CSV"
    elif lower.endswith(".xlsx"):
        kind = "XLSX"
    else:
        result = FileResult(file_name, "unknown")
        result.add_error(
            Issue(file_name, "unsupported file type; upload .csv or .xlsx files")
        )
        return result

    result = FileResult(file_name, kind)
    if not data:
        result.add_error(Issue(file_name, "file is empty"))
        return result

    try:
        header, body = (_rows_from_csv if kind == "CSV" else _rows_from_xlsx)(data)
    except FileRejected as exc:
        result.add_error(Issue(file_name, str(exc)))
        return result

    columns = [_text(h).lower() for h in header]
    missing = [c for c in REQUIRED_COLUMNS if c not in columns]
    duplicated = sorted({c for c in columns if c and columns.count(c) > 1})
    if missing or duplicated:
        if missing:
            result.add_error(
                Issue(
                    file_name,
                    "missing required column(s): "
                    + ", ".join(missing)
                    + ". The first row must be the canonical header; download the template.",
                    1,
                )
            )
        if duplicated:
            result.add_error(
                Issue(file_name, "duplicate column(s): " + ", ".join(duplicated), 1)
            )
        return result
    result.ignored_columns = [c or "(blank)" for c in columns if c not in REQUIRED_COLUMNS]
    index = {c: columns.index(c) for c in REQUIRED_COLUMNS}

    data_rows = [(i + 2, row) for i, row in enumerate(body) if not _is_blank_row(row)]
    if len(data_rows) > MAX_ROWS_PER_FILE:
        result.add_error(
            Issue(file_name, f"more than {MAX_ROWS_PER_FILE:,} data rows; split the file")
        )
        return result
    if not data_rows:
        result.add_error(Issue(file_name, "file has a header but no data rows"))
        return result

    seen: dict[tuple[str, str], Record] = {}
    for row_number, row in data_rows:
        result.rows_read += 1
        raw = {c: (row[i] if i < len(row) else None) for c, i in index.items()}
        record, issues = _parse_row(raw, file_name, row_number)
        for issue in issues:
            result.add_error(issue)
        if record is None:
            continue
        prior = seen.get(record.key)
        if prior is None:
            seen[record.key] = record
            result.records.append(record)
        elif prior.content == record.content:
            result.duplicates_ignored += 1
        else:
            result.add_error(_conflict_issue(prior, record))
    if not result.ok:
        result.records = []
    return result


def _conflict_issue(first: Record, second: Record) -> Issue:
    diffs = []
    names = ("account_ref", "record_type", "category", "date", "amount", "status")
    for name, a, b in zip(names, first.content, second.content):
        if a != b:
            diffs.append(f"{name} {a} vs {b}")
    return Issue(
        second.file_name,
        f"conflicting duplicate: transaction_id '{second.transaction_id}' from "
        f"source '{second.source_system}' was already read from "
        f"{first.file_name} row {first.row_number} with different values "
        f"({'; '.join(diffs)}). Fix the source export so each ID has one version.",
        second.row_number,
        "transaction_id",
    )


def combine(files: list[FileResult]) -> IngestResult:
    """Merge validated files, ignoring exact repeats and rejecting conflicts.

    The merged list is sorted by (source_system, transaction_id) so that upload
    order cannot influence anything downstream.
    """
    merged: dict[tuple[str, str], Record] = {}
    conflicts: list[Issue] = []
    duplicates = sum(f.duplicates_ignored for f in files)
    for f in files:
        if not f.ok:
            continue
        for record in f.records:
            prior = merged.get(record.key)
            if prior is None:
                merged[record.key] = record
                f.unique_records += 1
            elif prior.content == record.content:
                duplicates += 1
                f.duplicates_ignored += 1
            else:
                conflicts.append(_conflict_issue(prior, record))
    records = sorted(merged.values(), key=lambda r: r.key)
    return IngestResult(files=files, records=records, conflicts=conflicts, duplicates_ignored=duplicates)


def ingest(uploads: list[tuple[str, bytes]]) -> IngestResult:
    """Read every upload, then combine. Upload order does not affect output."""
    ordered = sorted(uploads, key=lambda u: (u[0], u[1]))
    return combine([read_upload(name, data) for name, data in ordered])
