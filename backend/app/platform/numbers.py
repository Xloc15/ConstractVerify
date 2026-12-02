"""Đọc số kiểu Việt Nam trong lời văn và kiểm số lạ (dùng chung cho output_guard và chat).

"10.300.000đ" → 10300000; "114,06%" → 114.06. Tham chiếu điều luật và ngày tháng bị bỏ qua.
"""

import re
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

# Tham chiếu pháp luật và mốc thời gian không phải "con số của khoản vay".
_STRIP = [
    re.compile(r"(?i)\b(điều|khoản|điểm|kỳ)\s+\d+"),
    re.compile(r"\d+/\d{4}/[\wĐđ\-]+"),
    re.compile(r"\b(BLDS|BLHS|BVQLNTD)\s*\d{4}"),
    re.compile(r"\b\d{1,2}/\d{1,2}/\d{4}\b"),
]
_NUMBER = re.compile(r"\d{1,3}(?:\.\d{3})+(?:,\d+)?|\d+(?:,\d+)?")


def tokens(text: str) -> list[tuple[Decimal, int]]:
    """(giá trị, số chữ số thập phân). "10.300.000đ" → 10300000; "114,06%" → 114.06."""
    for pattern in _STRIP:
        text = pattern.sub(" ", text)
    out = []
    for match in _NUMBER.findall(text):
        raw = match.replace(".", "")
        whole, _, frac = raw.partition(",")
        try:
            out.append((Decimal(f"{whole}.{frac}" if frac else whole), len(frac)))
        except InvalidOperation:
            continue
    return out


def unknown_numbers(text: str, allowed: set[Decimal]) -> list[Decimal]:
    bad = []
    for value, places in tokens(text):
        step = Decimal(1).scaleb(-places)
        if not any(a.quantize(step, rounding=ROUND_HALF_UP) == value for a in allowed):
            bad.append(value)
    return bad
