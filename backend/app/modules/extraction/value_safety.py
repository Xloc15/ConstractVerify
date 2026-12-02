"""Normalize only explicit rate units; never compute a contractual rate."""

import re
from decimal import Decimal, InvalidOperation

from app.contracts.numeric_input import finite_decimal

from .diagnostics import ExtractionIssue

UNITS = {"ngay": "day", "tuan": "week", "thang": "month", "nam": "year"}


def normalize_rate(value, path, quote):
    if not isinstance(value, dict) or value.get("kind") != "rate":
        return value
    if path not in {"fields.interest", "fields.late_interest", "fields.breach_penalty"}:
        return value
    if value.get("rate") is not None:
        finite_decimal(value["rate"])
    # Reject the proposed percentage only when it is the relative multiplier;
    # a longer evidence span can also mention an independent, valid annual rate.
    relative = re.findall(
        r"(?<![\d.,])(\d+(?:[.,]\d+)?)\s*%\s*"
        r"(?:(?:cua|so voi|voi)\s+)?(?:muc\s+)?lai\s+(?:suat|vay)",
        quote,
    )
    try:
        rate = Decimal(str(value.get("rate")))
    except InvalidOperation:
        return value
    if any(Decimal(number.replace(",", ".")) / 100 == rate for number in relative):
        raise ExtractionIssue("relative_rate_requires_review", path)
    # Literal normalization only: match the SAME percentage and an explicit unit.
    matches = re.findall(
        r"(?<![\d.,])(\d+(?:[.,]\d+)?)\s*%\s*(?:/|moi|mot|tren)\s*(ngay|tuan|thang|nam)\b",
        quote,
    )
    percentages = re.findall(r"(?<![\d.,])(\d+(?:[.,]\d+)?)\s*%", quote)
    if percentages and not any(Decimal(n.replace(",", ".")) / 100 == rate for n in percentages):
        raise ExtractionIssue("rate_value_conflict", path)
    if not matches:
        return value
    try:
        rate = Decimal(str(value.get("rate")))
        units = {
            UNITS[unit]
            for number, unit in matches
            if Decimal(number.replace(",", ".")) / 100 == rate
        }
    except InvalidOperation:
        return value  # Strict DTO validation handles malformed values.
    if len(units) == 1:
        unit = next(iter(units))
        if value.get("period") is None:
            value = {**value, "period": unit}
        elif value["period"] != unit:
            raise ExtractionIssue("rate_period_conflict", path)
    elif len(units) > 1:
        raise ExtractionIssue("rate_period_conflict", path)
    return value
