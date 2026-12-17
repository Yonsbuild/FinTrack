"""Engine tests. The worked example matches docs/CALCULATIONS.md section 3."""

import random
from datetime import date, timedelta
from decimal import Decimal

import pytest

from conftest import AS_OF, assumptions, rec
from forecast_tool.calendars import CalendarError
from forecast_tool.engine import build_forecast
from forecast_tool.ingest import Record

D = Decimal


def worked_example():
    return [
        # Account A
        rec("A", "CHARGE", "TUITION", "2026-08-10", "1000.00"),
        rec("A", "DISCOUNT", "INSTITUTIONAL_AWARD", "2026-08-10", "200.00"),
        rec("A", "RECEIPT", "STUDENT_PAYMENT", "2026-09-01", "300.00"),
        rec("A", "EXPECTED_PAYMENT", "PAYMENT_PLAN", "2026-11-01", "250.00"),
        rec("A", "EXPECTED_PAYMENT", "PAYMENT_PLAN", "2026-12-01", "250.00"),
        rec("A", "EXPECTED_PAYMENT", "PAYMENT_PLAN", "2027-02-01", "100.00"),
        # Account B
        rec("B", "CHARGE", "TUITION", "2026-08-10", "800.00"),
        rec("B", "RECEIPT", "EXTERNAL_AID", "2026-08-28", "900.00"),
        rec("B", "REFUND", "STUDENT_REFUND", "2026-09-10", "50.00"),
        # Account C
        rec("C", "CHARGE", "TUITION", "2026-08-10", "333.33"),
        rec("C", "EXPECTED_PAYMENT", "EXTERNAL_AID", "2026-11-10", "333.33"),
    ]


def test_worked_example_by_hand():
    fc = build_forecast(worked_example(), assumptions(rate="90"))
    assert fc.charges == D("2133.33")
    assert fc.discounts == D("200.00")
    assert fc.net_billed == D("1933.33")
    assert fc.receipts == D("1200.00")
    assert fc.refunds == D("50.00")
    assert fc.net_cash == D("1150.00")
    assert fc.net_balance == D("783.33")
    assert fc.receivables == D("833.33")
    assert fc.credit_balances == D("50.00")
    assert fc.future_scheduled_gross == D("933.33")
    assert fc.future_matched == D("833.33")
    assert fc.future_unmatched == D("100.00")
    assert fc.unscheduled_receivable == D("0.00")
    got = {h.key: (h.scheduled, h.projected) for h in fc.horizons}
    assert got == {
        "d30": (D("583.33"), D("525.00")),
        "d60": (D("833.33"), D("750.00")),
        "d90": (D("833.33"), D("750.00")),
        "term": (D("833.33"), D("750.00")),
        "year": (D("833.33"), D("750.00")),
    }
    assert fc.reconciles


def test_worked_example_with_delay():
    fc = build_forecast(worked_example(), assumptions(rate="90", delay=20))
    got = {h.key: h.scheduled for h in fc.horizons}
    # 11-01 -> 11-21, 11-10 -> 11-30, 12-01 -> 12-21
    assert got["d30"] == D("0.00")
    assert got["d60"] == D("583.33")
    assert got["term"] == D("583.33")  # Fall ends 12-18; 12-21 falls outside
    assert got["d90"] == D("833.33")
    assert fc.horizon("d60").projected == D("525.00")


def test_rounding_is_per_line_then_summed():
    recs = [rec("A", "CHARGE", "TUITION", "2026-08-10", "1.00")] + [
        rec("A", "EXPECTED_PAYMENT", "PAYMENT_PLAN", "2026-11-01", "0.05") for _ in range(3)
    ]
    h = build_forecast(recs, assumptions(rate="50")).horizon("d30")
    assert h.scheduled == D("0.15")
    assert h.projected == D("0.09")  # 3 x round(0.025)=0.03, not round(0.075)=0.08


def test_no_schedule_forecasts_zero_and_warns():
    recs = [rec("A", "CHARGE", "TUITION", "2026-08-10", "5000.00")]
    fc = build_forecast(recs, assumptions())
    assert all(h.projected == 0 and h.scheduled == 0 for h in fc.horizons)
    assert fc.unscheduled_receivable == D("5000.00")
    codes = {f.code for f in fc.findings}
    assert {"no_schedule", "unscheduled_receivable"} <= codes


def test_expected_never_exceeds_receivable():
    recs = [
        rec("A", "CHARGE", "TUITION", "2026-08-10", "1000.00"),
        rec("A", "EXPECTED_PAYMENT", "PAYMENT_PLAN", "2026-11-01", "800.00"),
        rec("A", "EXPECTED_PAYMENT", "PAYMENT_PLAN", "2026-11-02", "800.00"),
        rec("Z", "EXPECTED_PAYMENT", "EXTERNAL_AID", "2026-11-03", "500.00"),  # no charges at all
    ]
    fc = build_forecast(recs, assumptions())
    assert fc.future_matched == D("1000.00")
    assert fc.future_unmatched == D("1100.00")  # 600 + 500
    assert fc.horizon("year").scheduled == D("1000.00")
    f = next(f for f in fc.findings if f.code == "unmatched_excess")
    assert f.count == 2 and f.amount == D("1100.00")
    assert len(f.details) == 2


def test_overdue_is_reported_not_forecast_and_due_on_as_of_is_overdue():
    recs = [
        rec("A", "CHARGE", "TUITION", "2026-08-10", "1000.00"),
        rec("A", "EXPECTED_PAYMENT", "PAYMENT_PLAN", AS_OF.isoformat(), "400.00"),
        rec("A", "EXPECTED_PAYMENT", "PAYMENT_PLAN", "2026-09-01", "400.00"),
        rec("A", "EXPECTED_PAYMENT", "PAYMENT_PLAN", "2026-10-16", "400.00"),
    ]
    fc = build_forecast(recs, assumptions())
    assert fc.overdue_gross == D("800.00")
    assert fc.future_matched == D("400.00")
    assert fc.overdue_matched == D("600.00")  # future first, then overdue from what remains
    assert fc.overdue_unmatched == D("200.00")
    assert fc.horizon("d30").scheduled == D("400.00")
    assert fc.unscheduled_receivable == D("0.00")


def test_future_is_matched_before_overdue():
    # Paid-late case: the overdue installment was in fact paid, so the balance
    # only covers the future installment, which must still be forecast.
    recs = [
        rec("A", "CHARGE", "TUITION", "2026-08-10", "1000.00"),
        rec("A", "RECEIPT", "STUDENT_PAYMENT", "2026-10-01", "500.00"),
        rec("A", "EXPECTED_PAYMENT", "PAYMENT_PLAN", "2026-09-15", "500.00"),
        rec("A", "EXPECTED_PAYMENT", "PAYMENT_PLAN", "2026-11-15", "500.00"),
    ]
    fc = build_forecast(recs, assumptions())
    assert fc.future_matched == D("500.00")
    assert fc.overdue_matched == D("0.00")
    assert fc.overdue_unmatched == D("500.00")


def test_posted_after_as_of_void_and_cancelled_are_excluded():
    recs = [
        rec("A", "CHARGE", "TUITION", "2026-08-10", "1000.00"),
        rec("A", "RECEIPT", "STUDENT_PAYMENT", "2026-10-16", "100.00"),  # after as-of
        rec("A", "RECEIPT", "STUDENT_PAYMENT", "2026-09-01", "200.00", status="VOID"),
        rec("A", "EXPECTED_PAYMENT", "PAYMENT_PLAN", "2026-11-01", "300.00", status="CANCELLED"),
    ]
    fc = build_forecast(recs, assumptions())
    assert fc.receipts == D("0.00")
    assert fc.receivables == D("1000.00")
    assert fc.excluded_after_as_of == (1, D("100.00"))
    assert fc.excluded_void == (1, D("200.00"))
    assert fc.excluded_cancelled == (1, D("300.00"))
    assert fc.horizon("year").scheduled == D("0.00")


def test_posted_on_as_of_is_included():
    recs = [rec("A", "CHARGE", "TUITION", AS_OF.isoformat(), "10.00")]
    assert build_forecast(recs, assumptions()).charges == D("10.00")


def test_discounts_are_not_cash_and_refunds_increase_balance():
    recs = [
        rec("A", "CHARGE", "TUITION", "2026-08-10", "1000.00"),
        rec("A", "DISCOUNT", "INSTITUTIONAL_AWARD", "2026-08-10", "400.00"),
        rec("A", "RECEIPT", "EXTERNAL_AID", "2026-08-20", "600.00"),
        rec("A", "REFUND", "AID_RETURN", "2026-09-20", "100.00"),
    ]
    fc = build_forecast(recs, assumptions())
    assert fc.receipts == D("600.00")  # the award is not cash
    assert fc.net_cash == D("500.00")
    assert fc.net_balance == D("100.00")  # 1000 - 400 - 600 + 100
    assert fc.receivables == D("100.00")


def test_credit_balances_not_netted_against_receivables():
    recs = [
        rec("A", "CHARGE", "TUITION", "2026-08-10", "1000.00"),
        rec("B", "CHARGE", "TUITION", "2026-08-10", "100.00"),
        rec("B", "RECEIPT", "STUDENT_PAYMENT", "2026-08-11", "400.00"),
        rec("B", "EXPECTED_PAYMENT", "PAYMENT_PLAN", "2026-11-01", "50.00"),
    ]
    fc = build_forecast(recs, assumptions())
    assert fc.receivables == D("1000.00")
    assert fc.credit_balances == D("300.00")
    assert fc.net_balance == D("700.00")
    assert fc.future_matched == D("0.00")  # B is in credit: nothing to collect


def test_semester_and_annual_boundaries_are_inclusive_calendar_dates():
    recs = [
        rec("A", "CHARGE", "TUITION", "2026-08-10", "10000.00"),
        rec("A", "EXPECTED_PAYMENT", "PAYMENT_PLAN", "2026-12-18", "100.00"),  # Fall last day
        rec("A", "EXPECTED_PAYMENT", "PAYMENT_PLAN", "2026-12-19", "200.00"),
        rec("A", "EXPECTED_PAYMENT", "PAYMENT_PLAN", "2027-06-30", "400.00"),  # year last day
        rec("A", "EXPECTED_PAYMENT", "PAYMENT_PLAN", "2027-07-01", "800.00"),
    ]
    fc = build_forecast(recs, assumptions())
    assert fc.horizon("term").end_date == date(2026, 12, 18)
    assert fc.horizon("term").scheduled == D("100.00")
    assert fc.horizon("year").end_date == date(2027, 6, 30)
    assert fc.horizon("year").scheduled == D("700.00")
    assert fc.beyond_annual_scheduled == D("800.00")


def test_day_horizons_are_inclusive_of_end_date():
    recs = [
        rec("A", "CHARGE", "TUITION", "2026-08-10", "10000.00"),
        rec("A", "EXPECTED_PAYMENT", "PAYMENT_PLAN", (AS_OF + timedelta(days=30)).isoformat(), "1.00"),
        rec("A", "EXPECTED_PAYMENT", "PAYMENT_PLAN", (AS_OF + timedelta(days=31)).isoformat(), "2.00"),
    ]
    fc = build_forecast(recs, assumptions())
    assert fc.horizon("d30").scheduled == D("1.00")
    assert fc.horizon("d60").scheduled == D("3.00")


def test_collection_rate_bounds():
    base = worked_example()
    assert build_forecast(base, assumptions(rate="0")).horizon("year").projected == D("0.00")
    assert build_forecast(base, assumptions(rate="100")).horizon("year").projected == D("833.33")


def test_assumption_validation():
    with pytest.raises(ValueError):
        build_forecast([], assumptions(rate="100.01"))
    with pytest.raises(ValueError):
        build_forecast([], assumptions(delay=366))
    with pytest.raises(CalendarError):
        build_forecast([], assumptions(as_of=date(2027, 8, 1)))


def test_engine_refuses_undeduplicated_records():
    r = rec("A", "CHARGE", "TUITION", "2026-08-10", "1.00", txn="X1")
    with pytest.raises(ValueError, match="de-duplicated"):
        build_forecast([r, r], assumptions())


def test_cross_source_duplicates_flagged_and_included():
    recs = [
        rec("A", "CHARGE", "TUITION", "2026-08-10", "1000.00"),
        rec("A", "RECEIPT", "STUDENT_PAYMENT", "2026-09-30", "250.00", source="SIS"),
        rec("A", "RECEIPT", "STUDENT_PAYMENT", "2026-09-30", "250.00", source="PAYPORTAL"),
        # same source twice is a legitimate second payment, not flagged
        rec("B", "RECEIPT", "STUDENT_PAYMENT", "2026-09-30", "10.00", source="SIS"),
        rec("B", "RECEIPT", "STUDENT_PAYMENT", "2026-09-30", "10.00", source="SIS"),
    ]
    fc = build_forecast(recs, assumptions())
    assert fc.receipts == D("520.00")  # included, not guessed away
    f = [f for f in fc.findings if f.code == "cross_source_duplicate"]
    assert len(f) == 1 and f[0].count == 1 and f[0].amount == D("250.00")


def test_award_double_count_flagged():
    recs = [
        rec("A", "CHARGE", "TUITION", "2026-08-10", "1000.00"),
        rec("A", "DISCOUNT", "INSTITUTIONAL_AWARD", "2026-08-10", "300.00"),
        rec("A", "RECEIPT", "EXTERNAL_AID", "2026-08-28", "300.00", source="FINAID"),
    ]
    fc = build_forecast(recs, assumptions())
    f = [f for f in fc.findings if f.code == "award_double_count"]
    assert len(f) == 1 and f[0].amount == D("300.00")


def _snapshot(fc):
    return (
        fc.charges, fc.discounts, fc.receipts, fc.refunds, fc.receivables, fc.credit_balances,
        fc.future_matched, fc.future_unmatched, fc.overdue_matched, fc.unscheduled_receivable,
        tuple((h.key, h.scheduled, h.projected, h.line_count, h.by_category) for h in fc.horizons),
        tuple((f.code, f.count, f.amount, f.details) for f in fc.findings),
    )


def test_input_order_does_not_change_results():
    recs = worked_example()
    expected = _snapshot(build_forecast(recs, assumptions(rate="87.5", delay=7)))
    rng = random.Random(1234)
    for _ in range(25):
        shuffled = recs[:]
        rng.shuffle(shuffled)
        assert _snapshot(build_forecast(shuffled, assumptions(rate="87.5", delay=7))) == expected


def _random_records(rng, n):
    types = {
        "CHARGE": ["TUITION", "FEE"],
        "DISCOUNT": ["INSTITUTIONAL_AWARD", "TUITION_WAIVER"],
        "RECEIPT": ["STUDENT_PAYMENT", "EXTERNAL_AID", "THIRD_PARTY_SPONSOR"],
        "REFUND": ["STUDENT_REFUND", "AID_RETURN"],
        "EXPECTED_PAYMENT": ["PAYMENT_PLAN", "EXTERNAL_AID", "THIRD_PARTY_SPONSOR"],
    }
    out = []
    for i in range(n):
        t = rng.choice(list(types))
        status = rng.choice(["SCHEDULED", "SCHEDULED", "CANCELLED"] if t == "EXPECTED_PAYMENT" else ["POSTED", "POSTED", "POSTED", "VOID"])
        when = date(2026, 7, 1) + timedelta(days=rng.randrange(0, 420))
        amt = D(rng.randrange(1, 500000)) / 100
        out.append(Record(rng.choice(["S1", "S2"]), f"R{i}", f"ACCT{rng.randrange(12)}", t, rng.choice(types[t]), when, amt.quantize(D("0.01")), status))
    return out


@pytest.mark.parametrize("seed", range(40))
def test_invariants_hold_on_random_data(seed):
    rng = random.Random(seed)
    recs = _random_records(rng, rng.randrange(1, 120))
    fc = build_forecast(recs, assumptions(rate=str(rng.choice([0, 50, 87.5, 100])), delay=rng.randrange(0, 60)))
    assert fc.reconciles
    for h in fc.horizons:
        assert 0 <= h.projected <= h.scheduled <= fc.receivables
    d = {h.key: h.scheduled for h in fc.horizons}
    assert d["d30"] <= d["d60"] <= d["d90"]
    assert d["term"] <= d["year"]
