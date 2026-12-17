"""Deterministic collections forecast engine. Pure functions, no Flask.

See docs/CALCULATIONS.md for the full, worked description. Summary:

Posted activity (status POSTED, dated on or before the as-of date), per account:

    net billed   = charges - discounts
    balance      = net billed - receipts + refunds
    receivable   = max(balance, 0)        credit balance = max(-balance, 0)

Scheduled payments (EXPECTED_PAYMENT, status SCHEDULED), per account:

    * future items (due after as-of) are matched against the receivable in
      due-date order; any part above the receivable is "unmatched excess",
      reported as an exception and never forecast;
    * overdue items (due on/before as-of) are matched next against whatever
      receivable remains; they are reported, never forecast;
    * receivable left after matching is "unscheduled": no receipts are
      invented for it.

Forecast: each matched future line is shifted by the assumed payment delay,
multiplied by the collection rate and rounded to the cent (ROUND_HALF_UP);
horizon totals are cumulative sums over (as-of, horizon end].
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal
from typing import Iterable

from .calendars import AcademicCalendar
from .ingest import Record
from .money import ZERO, apply_rate
from .schema import RECORD_TYPES

DAY_HORIZONS = (30, 60, 90)
MAX_DELAY_DAYS = 365


@dataclass(frozen=True)
class Assumptions:
    as_of: date
    collection_rate_pct: Decimal
    payment_delay_days: int
    calendar: AcademicCalendar

    def validate(self) -> None:
        if not (ZERO <= self.collection_rate_pct <= Decimal(100)):
            raise ValueError("collection rate must be between 0 and 100")
        if not (0 <= self.payment_delay_days <= MAX_DELAY_DAYS):
            raise ValueError(f"payment delay must be between 0 and {MAX_DELAY_DAYS} days")
        self.calendar.term_for(self.as_of)  # raises CalendarError if not covered


@dataclass(frozen=True)
class Horizon:
    key: str
    label: str
    end_date: date
    days: int
    scheduled: Decimal  # matched future amount effective in the window (before rate)
    projected: Decimal  # sum of per-line rate-applied, cent-rounded amounts
    line_count: int
    by_category: tuple[tuple[str, Decimal, Decimal], ...]  # (category, scheduled, projected)

    @property
    def not_expected(self) -> Decimal:
        return self.scheduled - self.projected


@dataclass(frozen=True)
class Finding:
    """An exception or warning. ``details`` may name source/transaction IDs and
    is shown on screen only; it is never written into the HTML report."""

    level: str  # "warning" or "info"
    code: str
    title: str
    message: str
    count: int
    amount: Decimal
    details: tuple[str, ...] = ()


@dataclass(frozen=True)
class ReconLine:
    label: str
    left: Decimal
    right: Decimal
    formula: str

    @property
    def ties(self) -> bool:
        return self.left == self.right


@dataclass
class Forecast:
    assumptions: Assumptions
    term_name: str
    # posted activity
    charges: Decimal = ZERO
    discounts: Decimal = ZERO
    receipts: Decimal = ZERO
    refunds: Decimal = ZERO
    by_category: dict[tuple[str, str], Decimal] = field(default_factory=dict)
    # balances
    net_balance: Decimal = ZERO
    receivables: Decimal = ZERO
    credit_balances: Decimal = ZERO
    accounts_total: int = 0
    accounts_with_receivable: int = 0
    accounts_with_credit: int = 0
    # schedule
    future_scheduled_gross: Decimal = ZERO
    future_matched: Decimal = ZERO
    future_unmatched: Decimal = ZERO
    overdue_gross: Decimal = ZERO
    overdue_matched: Decimal = ZERO
    overdue_unmatched: Decimal = ZERO
    unscheduled_receivable: Decimal = ZERO
    beyond_annual_scheduled: Decimal = ZERO
    # forecast
    horizons: list[Horizon] = field(default_factory=list)
    # counts
    record_counts: dict[str, int] = field(default_factory=dict)
    excluded_void: tuple[int, Decimal] = (0, ZERO)
    excluded_cancelled: tuple[int, Decimal] = (0, ZERO)
    excluded_after_as_of: tuple[int, Decimal] = (0, ZERO)
    findings: list[Finding] = field(default_factory=list)
    reconciliation: list[ReconLine] = field(default_factory=list)

    @property
    def net_billed(self) -> Decimal:
        return self.charges - self.discounts

    @property
    def net_cash(self) -> Decimal:
        return self.receipts - self.refunds

    def horizon(self, key: str) -> Horizon:
        for h in self.horizons:
            if h.key == key:
                return h
        raise KeyError(key)

    def category_total(self, record_type: str, category: str) -> Decimal:
        return self.by_category.get((record_type, category), ZERO)

    @property
    def reconciles(self) -> bool:
        return all(line.ties for line in self.reconciliation)


@dataclass
class _Line:
    """One scheduled payment after matching (internal)."""

    record: Record
    matched: Decimal
    effective: date
    projected: Decimal


def _sum(values: Iterable[Decimal]) -> Decimal:
    total = ZERO
    for v in values:
        total += v
    return total


def build_forecast(records: Iterable[Record], assumptions: Assumptions) -> Forecast:
    assumptions.validate()
    as_of = assumptions.as_of
    rate = assumptions.collection_rate_pct
    delay = timedelta(days=assumptions.payment_delay_days)
    term = assumptions.calendar.term_for(as_of)

    # Deterministic order regardless of input order.
    records = sorted(records, key=lambda r: r.key)
    keys = [r.key for r in records]
    if len(set(keys)) != len(keys):
        raise ValueError("records must be de-duplicated with ingest.combine() first")

    fc = Forecast(assumptions=assumptions, term_name=term.name)
    fc.record_counts = {t: 0 for t in RECORD_TYPES}
    findings: list[Finding] = []

    balance: dict[str, Decimal] = defaultdict(lambda: ZERO)
    accounts_posted: set[str] = set()
    scheduled: dict[str, list[Record]] = defaultdict(list)
    void_n, void_amt = 0, ZERO
    canc_n, canc_amt = 0, ZERO
    late_n, late_amt = 0, ZERO
    posted: list[Record] = []

    for r in records:
        fc.record_counts[r.record_type] += 1
        if r.record_type == "EXPECTED_PAYMENT":
            if r.status == "CANCELLED":
                canc_n, canc_amt = canc_n + 1, canc_amt + r.amount
            else:
                scheduled[r.account_ref].append(r)
            continue
        if r.status == "VOID":
            void_n, void_amt = void_n + 1, void_amt + r.amount
            continue
        if r.date > as_of:
            late_n, late_amt = late_n + 1, late_amt + r.amount
            continue
        posted.append(r)
        accounts_posted.add(r.account_ref)
        key = (r.record_type, r.category)
        fc.by_category[key] = fc.by_category.get(key, ZERO) + r.amount
        if r.record_type == "CHARGE":
            fc.charges += r.amount
            balance[r.account_ref] += r.amount
        elif r.record_type == "DISCOUNT":
            fc.discounts += r.amount
            balance[r.account_ref] -= r.amount
        elif r.record_type == "RECEIPT":
            fc.receipts += r.amount
            balance[r.account_ref] -= r.amount
        elif r.record_type == "REFUND":
            fc.refunds += r.amount
            balance[r.account_ref] += r.amount

    fc.excluded_void = (void_n, void_amt)
    fc.excluded_cancelled = (canc_n, canc_amt)
    fc.excluded_after_as_of = (late_n, late_amt)

    # ---- balances --------------------------------------------------------
    fc.accounts_total = len(accounts_posted | set(scheduled))
    for acct in sorted(accounts_posted):
        b = balance[acct]
        fc.net_balance += b
        if b > 0:
            fc.receivables += b
            fc.accounts_with_receivable += 1
        elif b < 0:
            fc.credit_balances += -b
            fc.accounts_with_credit += 1

    # ---- match schedules to receivables ----------------------------------
    lines: list[_Line] = []
    unmatched_future_n = 0
    unmatched_future_detail: list[str] = []
    overdue_n = 0
    overdue_unmatched_n = 0
    for acct in sorted(set(balance) | set(scheduled)):
        available = max(balance.get(acct, ZERO), ZERO)
        items = scheduled.get(acct, [])
        future = sorted((r for r in items if r.date > as_of), key=lambda r: (r.date, r.key))
        overdue = sorted((r for r in items if r.date <= as_of), key=lambda r: (r.date, r.key))
        for r in future:
            fc.future_scheduled_gross += r.amount
            take = min(r.amount, available)
            available -= take
            if take < r.amount:
                unmatched_future_n += 1
                fc.future_unmatched += r.amount - take
                unmatched_future_detail.append(
                    f"{r.source_system} {r.transaction_id}: {r.amount - take} of {r.amount} unmatched"
                )
            if take > 0:
                lines.append(_Line(r, take, r.date + delay, apply_rate(take, rate)))
        for r in overdue:
            overdue_n += 1
            fc.overdue_gross += r.amount
            take = min(r.amount, available)
            available -= take
            fc.overdue_matched += take
            if take < r.amount:
                overdue_unmatched_n += 1
                fc.overdue_unmatched += r.amount - take
        fc.unscheduled_receivable += available
    fc.future_matched = _sum(line.matched for line in lines)

    # ---- horizons ----------------------------------------------------------
    cal = assumptions.calendar
    ends: list[tuple[str, str, date]] = [
        (f"d{n}", f"{n} days", as_of + timedelta(days=n)) for n in DAY_HORIZONS
    ]
    ends.append(("term", f"Semester: {term.name}", term.end))
    ends.append(("year", f"Annual: {cal.year_label}", cal.year_end))
    categories = RECORD_TYPES["EXPECTED_PAYMENT"]["categories"]
    for key, label, end in ends:
        window = [line for line in lines if as_of < line.effective <= end]
        by_cat = tuple(
            (
                cat,
                _sum(l.matched for l in window if l.record.category == cat),
                _sum(l.projected for l in window if l.record.category == cat),
            )
            for cat in categories
        )
        fc.horizons.append(
            Horizon(
                key=key,
                label=label,
                end_date=end,
                days=(end - as_of).days,
                scheduled=_sum(l.matched for l in window),
                projected=_sum(l.projected for l in window),
                line_count=len(window),
                by_category=by_cat,
            )
        )
    fc.beyond_annual_scheduled = _sum(
        l.matched for l in lines if l.effective > cal.year_end
    )

    # ---- findings ----------------------------------------------------------
    if not any(scheduled.values()):
        findings.append(
            Finding(
                "warning",
                "no_schedule",
                "No expected-payment schedule supplied",
                "No SCHEDULED expected payments were uploaded, so every horizon "
                "forecasts $0.00. Receivables are reported but no receipts are invented.",
                0,
                ZERO,
            )
        )
    if unmatched_future_n:
        findings.append(
            Finding(
                "warning",
                "unmatched_excess",
                "Expected payments exceed the available receivable",
                "These scheduled amounts are larger than the account's outstanding "
                "balance and are excluded from the forecast. Check for duplicate "
                "schedules, payments already posted, or missing charges.",
                unmatched_future_n,
                fc.future_unmatched,
                tuple(unmatched_future_detail),
            )
        )
    if overdue_n:
        findings.append(
            Finding(
                "warning",
                "overdue",
                "Overdue scheduled payments",
                "Scheduled payments due on or before the as-of date that have not "
                "been posted as receipts. They are reported, not forecast. "
                f"{overdue_unmatched_n} of them exceed the remaining balance "
                "(possibly already paid).",
                overdue_n,
                fc.overdue_gross,
            )
        )
    if fc.unscheduled_receivable > 0:
        findings.append(
            Finding(
                "info",
                "unscheduled_receivable",
                "Receivable with no payment schedule",
                "Outstanding balance not covered by any scheduled payment. It is "
                "not forecast because there is no expected-payment record for it.",
                0,
                fc.unscheduled_receivable,
            )
        )
    if fc.credit_balances > 0:
        findings.append(
            Finding(
                "info",
                "credit_balances",
                "Accounts in credit",
                "Accounts where receipts exceed net billed charges. Shown separately; "
                "not netted against other accounts' receivables.",
                fc.accounts_with_credit,
                fc.credit_balances,
            )
        )
    if fc.beyond_annual_scheduled > 0:
        findings.append(
            Finding(
                "info",
                "beyond_annual",
                "Scheduled after the academic year end",
                "Matched scheduled payments whose (delayed) date falls after the "
                "annual horizon. They are outside every horizon.",
                sum(1 for l in lines if l.effective > cal.year_end),
                fc.beyond_annual_scheduled,
            )
        )
    if void_n:
        findings.append(
            Finding("info", "void", "VOID records excluded",
                    "Posted records with status VOID are excluded from all totals.",
                    void_n, void_amt)
        )
    if canc_n:
        findings.append(
            Finding("info", "cancelled", "CANCELLED schedules excluded",
                    "Expected payments with status CANCELLED are excluded.",
                    canc_n, canc_amt)
        )
    if late_n:
        findings.append(
            Finding("warning", "after_as_of", "Posted records dated after the as-of date",
                    "Posted records dated after the as-of date are excluded so the "
                    "balances reflect the as-of date. Re-run with a later as-of date "
                    "to include them.",
                    late_n, late_amt)
        )
    findings.extend(_cross_source_findings(posted, [r for v in scheduled.values() for r in v]))
    findings.extend(_award_double_count_findings(posted))
    fc.findings = findings

    # ---- reconciliation --------------------------------------------------
    fc.reconciliation = [
        ReconLine(
            "Net balance = net billed - receipts + refunds",
            fc.net_balance,
            fc.net_billed - fc.receipts + fc.refunds,
            "charges - discounts - receipts + refunds",
        ),
        ReconLine(
            "Net balance = receivables - credit balances",
            fc.net_balance,
            fc.receivables - fc.credit_balances,
            "sum of positive balances - sum of credit balances",
        ),
        ReconLine(
            "Receivables = matched future + matched overdue + unscheduled",
            fc.receivables,
            fc.future_matched + fc.overdue_matched + fc.unscheduled_receivable,
            "every receivable dollar is in exactly one bucket",
        ),
        ReconLine(
            "Scheduled future = matched + unmatched excess",
            fc.future_scheduled_gross,
            fc.future_matched + fc.future_unmatched,
            "unmatched excess is excluded from the forecast",
        ),
        ReconLine(
            "Matched future = annual horizon + after academic year",
            fc.future_matched,
            fc.horizon("year").scheduled + fc.beyond_annual_scheduled,
            "every matched future dollar is either in the annual view or after it",
        ),
    ]
    _check_invariants(fc)
    return fc


def _check_invariants(fc: Forecast) -> None:
    """Hard financial invariants. A failure here is a bug, never a data issue."""
    for line in fc.reconciliation:
        if not line.ties:
            raise AssertionError(f"reconciliation failed: {line.label}: {line.left} != {line.right}")
    for h in fc.horizons:
        if h.scheduled > fc.receivables:
            raise AssertionError(f"horizon {h.key} exceeds receivables")
        if h.projected > h.scheduled:
            raise AssertionError(f"horizon {h.key} projects more than scheduled")
    if fc.future_matched > fc.receivables:
        raise AssertionError("matched future collections exceed receivables")


def _cross_source_findings(posted: list[Record], expected: list[Record]) -> list[Finding]:
    """Flag records that look identical across different source systems.

    Without a shared key we cannot know whether two systems recorded the same
    payment, so they are kept in the totals and flagged for review.
    """
    groups: dict[tuple, list[Record]] = defaultdict(list)
    for r in posted + expected:
        groups[(r.account_ref, r.record_type, r.category, r.date, r.amount)].append(r)
    flagged = [g for g in groups.values() if len({r.source_system for r in g}) > 1]
    if not flagged:
        return []
    flagged.sort(key=lambda g: min(r.key for r in g))
    amount = ZERO
    details = []
    for g in flagged:
        # amount at risk of double counting = all but one copy
        amount += g[0].amount * (len(g) - 1)
        details.append(
            ", ".join(f"{r.source_system} {r.transaction_id}" for r in sorted(g, key=lambda r: r.key))
            + f" ({g[0].record_type} {g[0].category} {g[0].amount} on {g[0].date})"
        )
    return [
        Finding(
            "warning",
            "cross_source_duplicate",
            "Possible cross-source duplicates",
            "Records from different source systems share the same account, type, "
            "category, date and amount. They are INCLUDED in the totals (no shared "
            "key proves they are the same transaction); confirm and remove one copy "
            "from the source export if they are duplicates. Amount shown is the "
            "potential overstatement.",
            len(flagged),
            amount,
            tuple(details),
        )
    ]


def _award_double_count_findings(posted: list[Record]) -> list[Finding]:
    """Flag an institutional discount and an external-aid receipt of the same
    amount on the same account: a common sign of one award recorded twice."""
    discounts: dict[tuple[str, Decimal], list[Record]] = defaultdict(list)
    aid: dict[tuple[str, Decimal], list[Record]] = defaultdict(list)
    for r in posted:
        if r.record_type == "DISCOUNT":
            discounts[(r.account_ref, r.amount)].append(r)
        elif r.record_type == "RECEIPT" and r.category == "EXTERNAL_AID":
            aid[(r.account_ref, r.amount)].append(r)
    hits = sorted(set(discounts) & set(aid))
    if not hits:
        return []
    details = []
    amount = ZERO
    for k in hits:
        amount += k[1]
        ids = sorted(r.key for r in discounts[k] + aid[k])
        details.append(", ".join(f"{s} {t}" for s, t in ids) + f" ({k[1]})")
    return [
        Finding(
            "warning",
            "award_double_count",
            "Possible award counted as both discount and cash",
            "An account has an institutional discount and an external-aid receipt "
            "of the same amount. Discounts reduce billed tuition and are never cash; "
            "if this is one award recorded twice, correct the source. Both are "
            "currently included.",
            len(hits),
            amount,
            tuple(details),
        )
    ]
