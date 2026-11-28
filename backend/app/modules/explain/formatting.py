"""Định dạng số kiểu Việt Nam (dấu chấm hàng nghìn, dấu phẩy thập phân), ROUND_HALF_UP."""

from decimal import ROUND_HALF_UP, Decimal
from typing import Any


def money(value: int) -> str:
    return f"{int(value):,}".replace(",", ".") + "đ"


def _decimal(value: Decimal, places: int) -> str:
    text = format(value.quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP), "f")
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    whole, _, frac = text.partition(".")
    whole = f"{int(whole):,}".replace(",", ".")
    return whole + ("," + frac if frac else "")


def percent(rate: Decimal | str) -> str:
    return _decimal(Decimal(str(rate)) * 100, 2) + "%"


def multiple(value: Decimal | str) -> str:
    return _decimal(Decimal(str(value)), 1)


def render_params(params: dict[str, Any], field_labels: dict[str, str]) -> dict[str, str]:
    out: dict[str, str] = {}
    for key, value in params.items():
        if value is None:
            continue
        if key.endswith("_vnd"):
            out[key] = money(value)
        elif key.endswith("_rate"):
            out[key] = percent(value)
        elif key.endswith("_x"):
            out[key] = multiple(value)
        elif key == "missing_fields":
            labels = [field_labels.get(v.split("[")[0], v) for v in value]
            out[key] = ", ".join(dict.fromkeys(labels))
        elif isinstance(value, list):
            out[key] = ", ".join(map(str, value))
        else:
            out[key] = str(value)
    return out
