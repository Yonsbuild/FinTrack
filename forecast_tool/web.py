"""Flask front end: upload -> validate -> forecast -> downloadable report.

Stateless. Uploads are held in memory for the duration of one request and are
never written to disk, logged, or kept. No sessions, cookies or database.
"""

from __future__ import annotations

import base64
import csv
import io
from datetime import date, datetime, timezone
from pathlib import Path

from flask import Flask, Response, abort, jsonify, render_template, request, send_from_directory
from werkzeug.exceptions import RequestEntityTooLarge
from flask import Request

from . import __version__
from .calendars import PRESETS, CalendarError, custom_calendar
from .engine import MAX_DELAY_DAYS, Assumptions, build_forecast
from .ingest import ingest
from .money import parse_percentage
from .report import install_filters, render_report, report_filename, source_summaries
from .schema import COLUMN_HELP, RECORD_TYPES, REQUIRED_COLUMNS

MAX_UPLOAD_BYTES = 10 * 1024 * 1024
MAX_FILES = 20
EXAMPLES_DIR = Path(__file__).parent / "static" / "examples"
EXAMPLE_FILES = (
    "sis_ledger_export.csv",
    "payment_portal_export.xlsx",
    "financial_aid_schedule.csv",
)
EXAMPLE_AS_OF = "2026-10-15"
DEFAULT_CALENDAR = "ay2026-27"

CSP = (
    "default-src 'none'; style-src 'self'; img-src 'self' data:; "
    "form-action 'self'; base-uri 'none'; frame-ancestors 'none'"
)


class InMemoryRequest(Request):
    """Keep uploaded file parts in memory instead of spooling to temp files."""

    def _get_file_stream(self, total_content_length, content_type, filename=None, content_length=None):
        return io.BytesIO()


def _parse_form(form) -> tuple[Assumptions | None, list[str]]:
    errors: list[str] = []

    def iso(field: str, label: str) -> date | None:
        text = (form.get(field) or "").strip()
        if not text:
            errors.append(f"{label} is required (YYYY-MM-DD).")
            return None
        try:
            return date.fromisoformat(text)
        except ValueError:
            errors.append(f"{label} '{text}' is not a valid date; use YYYY-MM-DD.")
            return None

    as_of = iso("as_of", "As-of date")

    rate = None
    try:
        rate = parse_percentage(form.get("collection_rate", ""))
    except ValueError as exc:
        errors.append(str(exc).capitalize() + ".")

    delay_text = (form.get("payment_delay_days") or "0").strip()
    delay = None
    if delay_text.isdigit() and int(delay_text) <= MAX_DELAY_DAYS:
        delay = int(delay_text)
    else:
        errors.append(f"Assumed payment delay must be a whole number of days from 0 to {MAX_DELAY_DAYS}.")

    calendar = None
    key = form.get("calendar", "")
    if key == "custom":
        parts = [
            iso("term_start", "Custom term start"),
            iso("term_end", "Custom term end"),
            iso("year_start", "Custom academic year start"),
            iso("year_end", "Custom academic year end"),
        ]
        if all(parts):
            try:
                calendar = custom_calendar(form.get("term_name", ""), *parts)
            except CalendarError as exc:
                errors.append(f"Custom calendar: {exc}.")
    elif key in PRESETS:
        calendar = PRESETS[key]
    else:
        errors.append("Choose an academic calendar.")

    if errors:
        return None, errors
    assumptions = Assumptions(as_of=as_of, collection_rate_pct=rate, payment_delay_days=delay, calendar=calendar)
    try:
        assumptions.validate()
    except (CalendarError, ValueError) as exc:
        return None, [str(exc).capitalize() + "."]
    return assumptions, []


def create_app() -> Flask:
    app = Flask(__name__)
    app.request_class = InMemoryRequest
    app.config["MAX_CONTENT_LENGTH"] = MAX_UPLOAD_BYTES
    install_filters(app.jinja_env)

    def page_context(**extra):
        ctx = dict(
            presets=PRESETS,
            columns=REQUIRED_COLUMNS,
            column_help=COLUMN_HELP,
            record_types=RECORD_TYPES,
            examples=EXAMPLE_FILES,
            example_as_of=EXAMPLE_AS_OF,
            max_files=MAX_FILES,
            max_mb=MAX_UPLOAD_BYTES // (1024 * 1024),
            version=__version__,
            form={},
            form_errors=[],
            file_errors=[],
        )
        ctx.update(extra)
        return ctx

    @app.after_request
    def security_headers(resp: Response) -> Response:
        resp.headers.setdefault("Content-Security-Policy", CSP)
        resp.headers["X-Content-Type-Options"] = "nosniff"
        resp.headers["Referrer-Policy"] = "no-referrer"
        resp.headers["X-Frame-Options"] = "DENY"
        if request.method == "POST":
            resp.headers["Cache-Control"] = "no-store"
        return resp

    @app.get("/")
    def index():
        defaults = {
            "as_of": date.today().isoformat(),
            "collection_rate": "100",
            "payment_delay_days": "0",
            "calendar": DEFAULT_CALENDAR,
        }
        return render_template("index.html", **page_context(form=defaults))

    @app.post("/forecast")
    def forecast():
        form = request.form.to_dict()
        assumptions, form_errors = _parse_form(request.form)
        uploads = [f for f in request.files.getlist("files") if f and f.filename]
        if not uploads:
            form_errors.append("Add at least one CSV or XLSX file.")
        elif len(uploads) > MAX_FILES:
            form_errors.append(f"Upload at most {MAX_FILES} files at a time.")
        if form_errors:
            return render_template("index.html", **page_context(form=form, form_errors=form_errors)), 422

        result = ingest([(Path(u.filename).name, u.read()) for u in uploads])
        if not result.ok:
            return (
                render_template(
                    "index.html",
                    **page_context(form=form, file_errors=result.errors, file_results=result.files, conflicts=result.conflicts),
                ),
                422,
            )

        fc = build_forecast(result.records, assumptions)
        generated_at = datetime.now(timezone.utc)
        report_html = render_report(fc, result, generated_at)
        data_uri = "data:text/html;charset=utf-8;base64," + base64.b64encode(report_html.encode("utf-8")).decode("ascii")
        return render_template(
            "results.html",
            **page_context(
                fc=fc,
                a=assumptions,
                sources=source_summaries(result),
                duplicates_ignored=result.duplicates_ignored,
                report_uri=data_uri,
                report_name=report_filename(fc),
                report_bytes=len(report_html.encode("utf-8")),
            ),
        )

    @app.get("/template.csv")
    def template_csv():
        buf = io.StringIO()
        writer = csv.writer(buf, lineterminator="\n")
        writer.writerow(REQUIRED_COLUMNS)
        writer.writerow(["SIS", "EXAMPLE-0001", "ACCT-EXAMPLE", "CHARGE", "TUITION", "2026-08-24", "5000.00", "POSTED"])
        return Response(
            buf.getvalue(),
            mimetype="text/csv",
            headers={"Content-Disposition": "attachment; filename=canonical_template.csv"},
        )

    @app.get("/examples/<name>")
    def example(name: str):
        if name not in EXAMPLE_FILES:
            abort(404)
        return send_from_directory(EXAMPLES_DIR, name, as_attachment=True)

    @app.get("/healthz")
    def healthz():
        return jsonify(status="ok", version=__version__)

    @app.errorhandler(RequestEntityTooLarge)
    def too_large(_exc):
        msg = f"Upload is larger than {MAX_UPLOAD_BYTES // (1024 * 1024)} MB in total. Split the files and try again."
        defaults = {"collection_rate": "100", "payment_delay_days": "0", "calendar": DEFAULT_CALENDAR}
        return render_template("index.html", **page_context(form=defaults, form_errors=[msg])), 413

    @app.errorhandler(500)
    def server_error(_exc):
        # Deliberately generic: never echo upload contents.
        return render_template("error.html", **page_context()), 500

    return app
