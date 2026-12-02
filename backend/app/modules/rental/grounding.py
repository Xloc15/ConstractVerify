"""Đối chiếu giá trị AI trả về với câu trích nguyên văn (code, không LLM).

Nguyên tắc giống hợp đồng vay: AI chỉ chỉ ra dòng nguồn; câu trích do code cắt từ văn bản.
Giá trị không khớp câu trích thì KHÔNG bị bỏ mà để `ambiguous` để người dùng xác nhận.
"""

import re
import unicodedata
from datetime import date
from decimal import Decimal, InvalidOperation

_UNITS = {
    "ty": 1_000_000_000,
    "tỷ": 1_000_000_000,
    "tỉ": 1_000_000_000,
    "trieu": 1_000_000,
    "triệu": 1_000_000,
    "tr": 1_000_000,
    "nghin": 1_000,
    "nghìn": 1_000,
    "ngan": 1_000,
    "ngàn": 1_000,
    "k": 1_000,
}
_MONEY = re.compile(
    r"(?<![\d.,])(\d{1,3}(?:[.,\s]\d{3})+|\d+(?:[.,]\d+)?)\s*"
    r"(tỷ|tỉ|ty|triệu|trieu|tr|nghìn|nghin|ngàn|ngan|k)?(?![a-zà-ỹ])",
    re.IGNORECASE,
)
_INT = re.compile(r"(?<![\d.,])(\d{1,4})(?![\d.,]\d)")
_DATE = re.compile(r"(?<!\d)(\d{1,2})\s*[/.-]\s*(\d{1,2})\s*[/.-]\s*(\d{4})(?!\d)")
_DATE_WORDS = re.compile(r"ngày\s+(\d{1,2})\s+tháng\s+(\d{1,2})\s+năm\s+(\d{4})", re.IGNORECASE)
_ISO = re.compile(r"(\d{4})-(\d{2})-(\d{2})")

# Số đếm bằng chữ hay gặp trong hợp đồng thuê ("ba mươi ngày", "mười hai tháng").
_WORDS = {
    "một": 1, "hai": 2, "ba": 3, "bốn": 4, "sáu": 6, "bảy": 7, "tám": 8,
    "chín": 9, "mười": 10, "mười một": 11, "mười hai": 12, "mười lăm": 15,
    "hai mươi": 20, "ba mươi": 30, "bốn mươi lăm": 45, "sáu mươi": 60, "chín mươi": 90,
}  # fmt: skip


def _nfc(text: str) -> str:
    return unicodedata.normalize("NFC", text)


def money_values(text: str) -> set[int]:
    """Mọi số tiền viết được trong câu: 3.000.000 | 3,000,000 | 3 triệu | 3,5tr | 500k."""
    out: set[int] = set()
    for number, unit in _MONEY.findall(_nfc(text)):
        unit = (unit or "").lower()
        raw = number.replace(" ", "")
        try:
            if unit:
                value = Decimal(raw.replace(",", ".")) * _UNITS[unit]
            elif re.fullmatch(r"\d{1,3}(?:[.,]\d{3})+", raw):
                value = Decimal(raw.replace(".", "").replace(",", ""))
            else:
                value = Decimal(raw.replace(",", "."))
        except (InvalidOperation, KeyError):
            continue
        if value == value.to_integral_value() and value >= 0:
            out.add(int(value))
    return out


def parse_money(raw: str) -> int | None:
    values = money_values(str(raw))
    return max(values) if values else None


def count_values(text: str) -> set[int]:
    text = _nfc(text).lower()
    out = {int(n) for n in _INT.findall(text)}
    for words, value in _WORDS.items():
        if re.search(rf"(?<![a-zà-ỹ]){words}(?![a-zà-ỹ])", text):
            out.add(value)
    return out


def parse_count(raw: str) -> int | None:
    match = re.search(r"\d+", str(raw))
    return int(match.group()) if match else None


def date_values(text: str) -> set[date]:
    out: set[date] = set()
    text = _nfc(text)
    for d, m, y in _DATE.findall(text) + _DATE_WORDS.findall(text):
        try:
            out.add(date(int(y), int(m), int(d)))
        except ValueError:
            continue
    for y, m, d in _ISO.findall(text):
        try:
            out.add(date(int(y), int(m), int(d)))
        except ValueError:
            continue
    return out


def parse_date(raw: str) -> date | None:
    values = date_values(str(raw))
    return next(iter(values)) if len(values) == 1 else None


def lines_quote(text: str, start: int, end: int) -> str | None:
    lines = text.splitlines()
    if not 1 <= start <= end <= len(lines) or end - start > 12:
        return None
    return "\n".join(lines[start - 1 : end])


def supported(kind: str, value, quote: str, path: str = "") -> bool:
    """Giá trị có thể đọc ra từ chính câu trích hay không."""
    if kind == "money":
        return value in money_values(quote)
    if kind == "count":
        found = count_values(quote)
        if value in found:
            return True
        # "1 năm" / "một năm" → 12 tháng; chỉ chấp nhận quy đổi năm ↔ tháng cho thời hạn.
        return (
            path == "term_months"
            and value % 12 == 0
            and (value // 12) in found
            and ("năm" in quote.lower())
        )
    if kind == "date":
        return value in date_values(quote)
    return True
