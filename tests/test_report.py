import re
from datetime import datetime, timezone
from decimal import Decimal

from conftest import assumptions
from forecast_tool.engine import build_forecast
from forecast_tool.ingest import ingest
from forecast_tool.money import format_money
from forecast_tool.report import render_report

GENERATED = datetime(2026, 10, 15, 12, 0, tzinfo=timezone.utc)


def engine_figures(fc):
    """Every figure the report must show, computed straight from the engine."""
    out = {
        "receivables": fc.receivables, "receivables.recon": fc.receivables,
        "net_cash": fc.net_cash, "charges": fc.charges, "discounts": fc.discounts,
        "net_billed": fc.net_billed, "receipts": fc.receipts, "refunds": fc.refunds,
        "net_balance": fc.net_balance, "credit_balances": fc.credit_balances,
        "future_matched": fc.future_matched, "overdue_matched": fc.overdue_matched,
        "unscheduled": fc.unscheduled_receivable, "future_unmatched": fc.future_unmatched,
        "h.d90.projected.kpi": fc.horizon("d90").projected,
        "h.year.projected.kpi": fc.horizon("year").projected,
    }
    for h in fc.horizons:
        out[f"h.{h.key}.scheduled"] = h.scheduled
        out[f"h.{h.key}.projected"] = h.projected
    return {k: format_money(v) for k, v in out.items()}


def report_figures(html):
    return dict(re.findall(r'data-figure="([^"]+)">([^<]+)<', html))


def build(example_uploads, **kw):
    ing = ingest(example_uploads)
    fc = build_forecast(ing.records, assumptions(**kw))
    return ing, fc, render_report(fc, ing, GENERATED)


def test_report_figures_exactly_match_engine(example_uploads):
    _, fc, html = build(example_uploads, rate="92.5", delay=10)
    assert report_figures(html) == engine_figures(fc)


def test_report_contains_no_record_level_identifiers(example_uploads):
    ing, _, html = build(example_uploads)
    for r in ing.records:
        assert r.account_ref not in html
        assert r.transaction_id not in html
    assert "ACCT-" not in html


def test_report_is_self_contained(example_uploads):
    _, _, html = build(example_uploads)
    assert "<script" not in html.lower()
    assert "default-src 'none'" in html
    urls = set(re.findall(r"""(?:https?:)?//[^\s"'<>)]+""", html))
    assert urls == {"http://www.w3.org/2000/svg"}  # SVG namespace identifier only, never fetched
    assert "<link" not in html and "@import" not in html and "url(" not in html
    for key in ("d30", "d60", "d90", "term", "year"):
        assert f'id="h-{key}"' in html and f'id="p-{key}"' in html
        assert f"#h-{key}:checked ~ .hpanels #p-{key}" in html


def test_report_contents(example_uploads):
    _, fc, html = build(example_uploads)
    assert "As of October 15, 2026" in html
    for name in ("sis_ledger_export.csv", "payment_portal_export.xlsx", "financial_aid_schedule.csv"):
        assert name in html
    assert "Executive summary" in html and "Assumptions" in html
    assert "not a GAAP revenue-recognition statement" in html
    assert "Possible cross-source duplicates" in html


def test_report_escapes_filenames(example_uploads):
    uploads = [("<img src=x onerror=alert(1)>.csv", example_uploads[0][1])] + example_uploads[1:]
    _, _, html = build(uploads)
    assert "<img src=x" not in html and "&lt;img src=x" in html
