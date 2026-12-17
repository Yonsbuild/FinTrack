"""End-to-end Flask test-client tests: upload -> calculate -> export."""

import base64
import io
import re
from decimal import Decimal

import pytest

from conftest import assumptions
from forecast_tool.engine import build_forecast
from forecast_tool.ingest import ingest
from forecast_tool.money import format_money
from forecast_tool.web import MAX_UPLOAD_BYTES, InMemoryRequest, create_app
from test_report import engine_figures, report_figures


@pytest.fixture
def client():
    app = create_app()
    app.config["TESTING"] = True
    return app.test_client()


def form(uploads, **overrides):
    data = {"as_of": "2026-10-15", "collection_rate": "100", "payment_delay_days": "0", "calendar": "ay2026-27"}
    data.update(overrides)
    data["files"] = [(io.BytesIO(content), name) for name, content in uploads]
    return data


def post(client, data):
    return client.post("/forecast", data=data, content_type="multipart/form-data")


def extract_report(html):
    m = re.search(r'href="data:text/html;charset=utf-8;base64,([^"]+)" download="([^"]+)"', html)
    assert m, "download link missing"
    return base64.b64decode(m.group(1)).decode("utf-8"), m.group(2)


def test_health(client):
    r = client.get("/healthz")
    assert r.status_code == 200 and r.get_json()["status"] == "ok"


def test_landing_page(client):
    r = client.get("/")
    html = r.get_data(as_text=True)
    assert r.status_code == 200
    assert 'type="file"' in html and "multiple" in html and "Generate forecast" in html
    assert html.count('type="submit"') == 1
    for field in ("as_of", "collection_rate", "payment_delay_days", "calendar"):
        assert f'name="{field}"' in html
    assert "Content-Security-Policy" in r.headers and r.headers["X-Content-Type-Options"] == "nosniff"


def test_template_and_examples_download(client):
    r = client.get("/template.csv")
    assert r.status_code == 200 and "attachment" in r.headers["Content-Disposition"]
    assert r.get_data(as_text=True).splitlines()[0] == "source_system,transaction_id,account_ref,record_type,category,date,amount,status"
    for name in ("sis_ledger_export.csv", "payment_portal_export.xlsx", "financial_aid_schedule.csv"):
        assert client.get(f"/examples/{name}").status_code == 200
    assert client.get("/examples/../web.py").status_code == 404
    assert client.get("/examples/secret.csv").status_code == 404


def test_upload_to_report_smoke(client, example_uploads):
    r = post(client, form(example_uploads, collection_rate="92.5", payment_delay_days="10"))
    html = r.get_data(as_text=True)
    assert r.status_code == 200, html[:2000]
    assert r.headers["Cache-Control"] == "no-store"
    assert "All reconciliation checks tie" in html
    report, filename = extract_report(html)
    assert filename == "tuition-collections-forecast-2026-10-15.html"

    # Independently recompute with the engine and compare every figure.
    fc = build_forecast(ingest(example_uploads).records, assumptions(rate="92.5", delay=10))
    assert report_figures(report) == engine_figures(fc)
    assert report_figures(html) == engine_figures(fc)  # on-screen figures too
    assert report_figures(report)["h.year.projected"] == "$31,450.00"
    assert "ACCT-" not in report and "SIS-000" not in report
    # Record references are available on screen for follow-up, not in the report.
    assert "PP-000111" in html and "PP-000111" not in report


def test_upload_order_and_duplicate_uploads_do_not_change_figures(client, example_uploads):
    base, _ = extract_report(post(client, form(example_uploads)).get_data(as_text=True))
    reordered, _ = extract_report(post(client, form(list(reversed(example_uploads)))).get_data(as_text=True))
    doubled = example_uploads + [("copy_" + n, c) for n, c in example_uploads]
    dup, _ = extract_report(post(client, form(doubled)).get_data(as_text=True))
    assert report_figures(base) == report_figures(reordered) == report_figures(dup)
    # 1 in-file repeat in each portal copy + 60 records repeated across files
    assert "Exact repeats ignored across all files: 62." in dup


def test_invalid_files_block_forecast_with_actionable_errors(client, example_uploads):
    bad = ("broken.csv", b"source_system,transaction_id,account_ref,record_type,category,date,amount,status\n"
                         b"SIS,1,A,CHARGE,TUITION,2026-08-10,$100,POSTED\n")
    r = post(client, form(example_uploads + [bad]))
    html = r.get_data(as_text=True)
    assert r.status_code == 422
    assert "No forecast was produced" in html and "data:text/html" not in html
    assert "broken.csv, row 2, column &#39;amount&#39;" in html
    assert "sis_ledger_export.csv" in html and "passed" in html


def test_conflicting_duplicates_across_files_block_forecast(client):
    h = b"source_system,transaction_id,account_ref,record_type,category,date,amount,status\n"
    a = ("a.csv", h + b"SIS,1,A,CHARGE,TUITION,2026-08-10,100.00,POSTED\n")
    b = ("b.csv", h + b"SIS,1,A,CHARGE,TUITION,2026-08-10,150.00,POSTED\n")
    r = post(client, form([a, b]))
    assert r.status_code == 422
    assert "conflicting duplicate" in r.get_data(as_text=True)


@pytest.mark.parametrize("overrides,message", [
    ({"as_of": ""}, "As-of date is required"),
    ({"as_of": "10/15/2026"}, "is not a valid date"),
    ({"collection_rate": "101"}, "Collection rate cannot exceed 100"),
    ({"collection_rate": "abc"}, "Collection rate must be a number"),
    ({"payment_delay_days": "-1"}, "whole number of days"),
    ({"payment_delay_days": "400"}, "whole number of days"),
    ({"calendar": "nope"}, "Choose an academic calendar"),
    ({"as_of": "2027-08-01"}, "outside academic year"),
    ({"calendar": "custom", "term_start": "2027-01-11"}, "Custom term end is required"),
    ({"calendar": "custom", "term_start": "2026-08-24", "term_end": "2026-12-18",
      "year_start": "2026-07-01", "year_end": "2026-12-01"}, "must fall inside"),
])
def test_form_validation(client, example_uploads, overrides, message):
    r = post(client, form(example_uploads, **overrides))
    assert r.status_code == 422
    assert message in r.get_data(as_text=True).replace("&#39;", "'")


def test_no_files(client):
    r = post(client, form([]))
    assert r.status_code == 422 and "Add at least one CSV or XLSX file" in r.get_data(as_text=True)


def test_custom_calendar_end_to_end(client, example_uploads):
    r = post(client, form(example_uploads, calendar="custom", term_name="Autumn block",
                          term_start="2026-09-01", term_end="2026-11-30",
                          year_start="2026-09-01", year_end="2027-03-31"))
    assert r.status_code == 200
    report, _ = extract_report(r.get_data(as_text=True))
    figs = report_figures(report)
    # Matched lines through 2026-11-30: 6,500 (d30) + 11-15 1,500 + 11-20 8,500 + 11-30 2,000 + 11-30 2,000
    assert figs["h.term.projected"] == format_money(Decimal("20500.00"))
    assert "Semester: Autumn block" in report


def test_upload_too_large(client):
    big = b"x" * (MAX_UPLOAD_BYTES + 1)
    r = post(client, form([("big.csv", big)]))
    assert r.status_code == 413 and "larger than 10 MB" in r.get_data(as_text=True)


def test_uploads_are_spooled_in_memory_not_temp_files():
    stream = InMemoryRequest._get_file_stream(None, 50 * 1024 * 1024, "text/csv", "a.csv")
    assert isinstance(stream, io.BytesIO)
