"""Money handling. Every monetary value is a ``decimal.Decimal``.

Rounding policy (documented in docs/CALCULATIONS.md):

* Input amounts must already be whole cents (at most two decimal places);
  anything finer is rejected, never silently rounded.
* Sums of cent amounts are exact, so totals never need rounding.
* The only operation that can produce fractions of a cent is applying the
  collection rate. That is done once per expected-payment line and the result
  is rounded to the cent with ROUND_HALF_UP (0.005 -> 0.01). Horizon totals are
  sums of those already-rounded lines.
"""

from __future__ import annotations

import re
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

CENT = Decimal("0.01")
ZERO = Decimal("0.00")
HUNDRED = Decimal("100")
ROUNDING = ROUND_HALF_UP

_PLAIN_DECIMAL = re.compile(r"^\d+(\.\d{1,2})?$")


class AmountError(ValueError):
    """Raised when an input amount is not a positive whole-cent decimal."""


def round_money(value: Decimal) -> Decimal:
    """Round to the cent using the project's single rounding rule."""
    return value.quantize(CENT, rounding=ROUNDING)


def parse_amount(raw: object) -> Decimal:
    """Parse a positive amount with at most two decimal places.

    Accepts text like ``"1250"`` or ``"1250.50"`` and numeric spreadsheet cells.
    Rejects signs, currency symbols, thousands separators, exponents, zero and
    sub-cent precision. Direction (money in vs. out) comes from ``record_type``,
    never from the sign of the amount.
    """
    if isinstance(raw, bool) or raw is None:
        raise AmountError("amount is required")
    if isinstance(raw, int):
        text = str(raw)
    elif isinstance(raw, float):
        # repr() gives the shortest string that round-trips the stored double,
        # which is what the spreadsheet user typed for any cent-precision value.
        text = repr(raw)
        if text.endswith(".0"):
            text = text[:-2]
    elif isinstance(raw, Decimal):
        text = format(raw, "f")
    else:
        text = str(raw).strip()
    if not text:
        raise AmountError("amount is required")
    if text.startswith("-"):
        raise AmountError(
            f"amount '{text}' is negative; amounts must be positive and the "
            "record_type (e.g. REFUND) sets the direction"
        )
    if not _PLAIN_DECIMAL.match(text):
        raise AmountError(
            f"amount '{text}' is not a plain decimal with at most 2 decimal "
            "places (use e.g. 1234.56; no currency symbols, commas or spaces)"
        )
    try:
        value = Decimal(text)
    except InvalidOperation as exc:  # pragma: no cover - regex guards this
        raise AmountError(f"amount '{text}' is not a number") from exc
    if value == 0:
        raise AmountError("amount must be greater than zero")
    return value.quantize(CENT)


def parse_percentage(raw: str) -> Decimal:
    """Parse a percentage between 0 and 100 with at most two decimal places."""
    text = (raw or "").strip()
    if not re.match(r"^\d{1,3}(\.\d{1,2})?$", text):
        raise ValueError(
            "collection rate must be a number between 0 and 100 with at most "
            "2 decimal places (e.g. 92.5)"
        )
    value = Decimal(text)
    if value > HUNDRED:
        raise ValueError("collection rate cannot exceed 100")
    return value


def apply_rate(amount: Decimal, rate_pct: Decimal) -> Decimal:
    """Apply a percentage to a cent amount and round to the cent (HALF_UP)."""
    return round_money(amount * rate_pct / HUNDRED)


def format_money(value: Decimal) -> str:
    """Format as US dollars with thousands separators and exactly two decimals."""
    v = round_money(value)
    sign = "-" if v < 0 else ""
    return f"{sign}${abs(v):,.2f}"
