from decimal import Decimal

import pytest

from forecast_tool.money import AmountError, apply_rate, format_money, parse_amount, parse_percentage


@pytest.mark.parametrize("raw,expected", [
    ("1250", "1250.00"), ("1250.5", "1250.50"), ("0.01", "0.01"), (" 99.99 ", "99.99"),
    (1250, "1250.00"), (1250.0, "1250.00"), (1250.25, "1250.25"), (0.1, "0.10"), (Decimal("7.5"), "7.50"),
])
def test_parse_amount_valid(raw, expected):
    assert parse_amount(raw) == Decimal(expected)
    assert str(parse_amount(raw)) == expected


@pytest.mark.parametrize("raw,fragment", [
    ("-50.00", "negative"), ("$50", "plain decimal"), ("1,250.00", "plain decimal"), ("12.345", "plain decimal"),
    ("1e3", "plain decimal"), ("0", "greater than zero"), ("0.00", "greater than zero"), ("", "required"),
    (None, "required"), (True, "required"), ("abc", "plain decimal"), (1e-05, "plain decimal"), (-3, "negative"),
    ("NaN", "plain decimal"), ("12.", "plain decimal"),
])
def test_parse_amount_rejects(raw, fragment):
    with pytest.raises(AmountError) as exc:
        parse_amount(raw)
    assert fragment in str(exc.value)


def test_rounding_is_half_up_to_the_cent():
    assert apply_rate(Decimal("100.01"), Decimal("50")) == Decimal("50.01")  # 50.005 -> 50.01
    assert apply_rate(Decimal("0.05"), Decimal("50")) == Decimal("0.03")  # 0.025 -> 0.03
    assert apply_rate(Decimal("333.33"), Decimal("92.5")) == Decimal("308.33")  # 308.33025
    assert apply_rate(Decimal("333.33"), Decimal("90")) == Decimal("300.00")  # 299.997
    assert apply_rate(Decimal("123.45"), Decimal("100")) == Decimal("123.45")
    assert apply_rate(Decimal("123.45"), Decimal("0")) == Decimal("0.00")


def test_percentage_parsing():
    assert parse_percentage("92.5") == Decimal("92.5")
    assert parse_percentage("100") == Decimal("100")
    assert parse_percentage("0") == Decimal("0")
    for bad in ["101", "-1", "92.555", "", "abc", "50%"]:
        with pytest.raises(ValueError):
            parse_percentage(bad)


def test_format_money_is_exact():
    assert format_money(Decimal("1234567.8")) == "$1,234,567.80"
    assert format_money(Decimal("0")) == "$0.00"
    assert format_money(Decimal("-600")) == "-$600.00"
    assert format_money(Decimal("0.005")) == "$0.01"
