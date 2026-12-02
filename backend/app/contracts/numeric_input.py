"""Validate untrusted numeric proposals before literal normalization."""

from decimal import Decimal, InvalidOperation


def finite_decimal(value):
    if isinstance(value, bool) or not isinstance(value, (str, int, float, Decimal)):
        raise ValueError("invalid_numeric_type")
    try:
        number = Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError):
        raise ValueError("invalid_numeric_value") from None
    if not number.is_finite():
        raise ValueError("non_finite_numeric_value")
    return number
