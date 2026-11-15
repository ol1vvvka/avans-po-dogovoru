from __future__ import annotations

from decimal import Decimal

import pytest

from report.money import (
    MoneyError,
    format_console,
    format_csv,
    parse_amount,
    quantize_money,
)


def test_parse_two_places() -> None:
    assert parse_amount("300000.00") == Decimal("300000.00")
    assert parse_amount("0.1") == Decimal("0.1")
    assert parse_amount("100") == Decimal("100")


def test_parse_rejects_more_than_two_places() -> None:
    with pytest.raises(MoneyError) as exc:
        parse_amount("100000.001")
    assert exc.value.code == "BAD_AMOUNT_SCALE"


def test_parse_rejects_invalid() -> None:
    with pytest.raises(MoneyError) as exc:
        parse_amount("abc")
    assert exc.value.code == "BAD_AMOUNT"


def test_sum_tenths_is_exact() -> None:
    total = parse_amount("0.1") + parse_amount("0.2")
    assert isinstance(total, Decimal)
    assert quantize_money(total) == Decimal("0.30")
    assert total == Decimal("0.3")


def test_no_float_in_parsed_amounts() -> None:
    amount = parse_amount("15.50")
    assert type(amount) is Decimal
    assert not isinstance(amount, float)


def test_format_csv_two_places() -> None:
    assert format_csv(Decimal("15000")) == "15000.00"
    assert format_csv(Decimal("61855.67")) == "61855.67"


def test_format_console_thousands() -> None:
    assert format_console(Decimal("315000.00")) == "315 000.00"
    assert format_console(Decimal("15.5")) == "15.50"
