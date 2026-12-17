"""The synthetic example exports reproduce the hand-worked totals in docs/CALCULATIONS.md section 4."""

from decimal import Decimal as D

from conftest import assumptions
from forecast_tool.engine import build_forecast
from forecast_tool.ingest import ingest


def test_examples_import_cleanly(example_uploads):
    r = ingest(example_uploads)
    assert r.ok, [str(e) for e in r.errors]
    assert len(r.files) == 3 and r.duplicates_ignored == 1 and len(r.records) == 60
    assert {f.file_kind for f in r.files} == {"CSV", "XLSX"}
    assert {rec.source_system for rec in r.records} == {"SIS", "PAYPORTAL", "FINAID"}


def test_examples_match_hand_worked_totals(example_uploads):
    fc = build_forecast(ingest(example_uploads).records, assumptions())
    assert (fc.charges, fc.discounts, fc.net_billed) == (D("95000.00"), D("10000.00"), D("85000.00"))
    assert (fc.receipts, fc.refunds, fc.net_cash) == (D("41600.00"), D("1500.00"), D("40100.00"))
    assert fc.category_total("RECEIPT", "STUDENT_PAYMENT") == D("17000.00")
    assert fc.category_total("RECEIPT", "EXTERNAL_AID") == D("24600.00")
    assert (fc.net_balance, fc.receivables, fc.credit_balances) == (D("44900.00"), D("45500.00"), D("600.00"))
    assert (fc.accounts_with_receivable, fc.accounts_with_credit, fc.accounts_total) == (8, 1, 11)
    assert (fc.future_scheduled_gross, fc.future_matched, fc.future_unmatched) == (D("39200.00"), D("35000.00"), D("4200.00"))
    assert (fc.overdue_gross, fc.overdue_matched, fc.overdue_unmatched) == (D("4500.00"), D("2500.00"), D("2000.00"))
    assert fc.unscheduled_receivable == D("8000.00")
    assert fc.beyond_annual_scheduled == D("1000.00")
    assert {h.key: h.projected for h in fc.horizons} == {
        "d30": D("6500.00"), "d60": D("23000.00"), "d90": D("26500.00"),
        "term": D("24500.00"), "year": D("34000.00"),
    }
    codes = {f.code for f in fc.findings}
    assert {"unmatched_excess", "overdue", "cross_source_duplicate", "award_double_count",
            "void", "cancelled", "after_as_of", "credit_balances", "beyond_annual"} <= codes
    assert fc.reconciles


def test_examples_with_rate_and_delay(example_uploads):
    fc = build_forecast(ingest(example_uploads).records, assumptions(rate="92.5", delay=10))
    got = {h.key: (h.scheduled, h.projected) for h in fc.horizons}
    assert got["d30"] == (D("6500.00"), D("6012.50"))
    assert got["d60"] == (D("20500.00"), D("18962.50"))
    assert got["d90"] == (D("26500.00"), D("24512.50"))
    assert got["term"] == (D("20500.00"), D("18962.50"))
    assert got["year"] == (D("34000.00"), D("31450.00"))
