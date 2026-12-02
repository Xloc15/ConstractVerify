import re
import unicodedata
from decimal import Decimal

SMALL = {
    "không": 0,
    "một": 1,
    "mốt": 1,
    "hai": 2,
    "ba": 3,
    "bốn": 4,
    "tư": 4,
    "năm": 5,
    "lăm": 5,
    "sáu": 6,
    "bảy": 7,
    "tám": 8,
    "chín": 9,
}
SCALES = {"nghìn": 1000, "ngàn": 1000, "triệu": 1_000_000, "tỷ": 1_000_000_000}


def under_thousand(words: list[str]) -> int:
    words = list(words)
    value = 0
    if len(words) >= 2 and words[0] in SMALL and words[1] == "trăm":
        value = SMALL[words.pop(0)] * 100
        words.pop(0)
    if words and words[0] in {"linh", "lẻ"}:
        words.pop(0)
        if len(words) != 1:
            raise ValueError("Invalid units after linh/le")
    elif words and words[0] == "mười":
        value += 10
        words.pop(0)
    elif len(words) >= 2 and words[0] in SMALL and words[1] == "mươi":
        value += SMALL[words.pop(0)] * 10
        words.pop(0)
    if len(words) > 1 or words and words[0] not in SMALL:
        raise ValueError("Unsupported money words")
    return value + (SMALL[words[0]] if words else 0)


def parse_money(text: str) -> int:
    text = unicodedata.normalize("NFC", text).lower().strip().strip(" .;:!?\"“”()").strip()
    if not text:
        raise ValueError("Empty amount")
    match = re.fullmatch(
        r"(\d+(?:\.\d{3})*(?:,\d+)?)\s*(tỷ|triệu|tr|nghìn|ngàn|k|đồng|vnd|đ)?(?:\s*(?:đồng|vnd|đ))?",
        text,
    )
    if match:
        number, unit = match.groups()
        scale = {**SCALES, "tr": 1_000_000, "k": 1000}.get(unit, 1)
        amount = Decimal(number.replace(".", "").replace(",", ".")) * scale
        if amount != amount.to_integral_value():
            raise ValueError("Fractional VND")
        value = int(amount)
    else:
        words = re.sub(r"\s+đồng(?:\s+chẵn)?$", "", text).split()
        value, group, previous_scale = 0, [], 10**12
        for word in words:
            if word in SCALES:
                scale = SCALES[word]
                if scale >= previous_scale or not group:
                    raise ValueError("Unsupported scale order")
                value += under_thousand(group) * scale
                group, previous_scale = [], scale
            else:
                group.append(word)
        value += under_thousand(group)
    if not 0 <= value <= 100_000_000_000:
        raise ValueError("Money outside supported range")
    return value


def parse_daily_rate(text: str) -> dict:
    match = re.fullmatch(
        r"(.+?)/(?:(\d+)\s*)?(triệu|tr)/(ngày|tuần|tháng|năm)", text.strip().lower()
    )
    if not match:
        raise ValueError("Unsupported amount-per-unit rate")
    amount, count, unit, period = match.groups()
    return {
        "kind": "amount_per_unit",
        "amount": parse_money(amount),
        "per_principal": parse_money(f"{count or '1'} {unit}"),
        "period": {"ngày": "day", "tuần": "week", "tháng": "month", "năm": "year"}[period],
    }
