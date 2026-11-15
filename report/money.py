"""Точные денежные суммы: только Decimal, без float."""

from __future__ import annotations

from decimal import Decimal, InvalidOperation

TWOPLACES = Decimal("0.01")


class MoneyError(ValueError):
    """Некорректная денежная сумма."""

    def __init__(self, code: str, message: str) -> None:
        self.code = code
        ValueError.__init__(self, message)


def parse_amount(value: str) -> Decimal:
    """Разобрать сумму из строки CSV. Масштаб больше двух знаков — ошибка."""
    text = (value or "").strip()
    if text == "":
        raise MoneyError("BAD_AMOUNT", "пустая сумма")
    try:
        amount = Decimal(text)
    except InvalidOperation as exc:
        raise MoneyError("BAD_AMOUNT", f"не удалось разобрать сумму: {text!r}") from exc
    if not amount.is_finite():
        raise MoneyError("BAD_AMOUNT", f"сумма не конечна: {text!r}")
    _check_scale(amount, text)
    return amount


def _check_scale(amount: Decimal, original: str) -> None:
    exponent = amount.as_tuple().exponent
    if isinstance(exponent, int) and exponent < -2:
        raise MoneyError(
            "BAD_AMOUNT_SCALE",
            f"больше двух знаков после точки: {original!r}",
        )


def quantize_money(amount: Decimal) -> Decimal:
    """Округлить до копейки (для вывода и итоговых сумм отчёта)."""
    return amount.quantize(TWOPLACES)


def format_csv(amount: Decimal) -> str:
    """Машиночитаемо: точка, ровно два знака."""
    return format(quantize_money(amount), "f")


def format_console(amount: Decimal) -> str:
    """Читаемо: пробел как разделитель тысяч, точка как десятичный."""
    quantized = quantize_money(amount)
    sign = "-" if quantized < 0 else ""
    absolute = abs(quantized)
    integer_part, _, fraction = format(absolute, "f").partition(".")
    grouped = _group_thousands(integer_part)
    return f"{sign}{grouped}.{fraction}"


def _group_thousands(digits: str) -> str:
    if len(digits) <= 3:
        return digits
    parts: list[str] = []
    while digits:
        parts.append(digits[-3:])
        digits = digits[:-3]
    return " ".join(reversed(parts))
