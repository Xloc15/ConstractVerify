"""Literal zero normalization shared by intake and confirmation."""

import re
from decimal import Decimal

from app.contracts.source_text import fold


def normalize_prepayment(value, quote=None):
    if not isinstance(value, dict):
        return value
    value = dict(value)
    key = {"fixed_amount": "fee_amount", "rate": "fee_rate"}.get(value.get("fee_kind"))
    if key and value.get(key) is not None and Decimal(str(value[key])) == 0:
        # Preserve the explicit literal zero for downstream/UI compatibility.
        value["fee_kind"] = "none"
    if quote is not None and value.get("fee_kind") == "none" and value.get("allowed") != "no":
        f = fold(quote)
        free = re.search(
            r"(?:khong\s+(?:thu\s+)?phi|mien\s+phi|phi[^.;]{0,70}(?:bang|la|:)\s*0\s*(?:dong|d\b|%))",
            f,
        )
        if not free and not key:
            value["fee_kind"] = "unknown"
    return value
