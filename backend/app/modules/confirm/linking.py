"""Validate a money occurrence against the meaning and value of its target."""

import re

from app.contracts.source_text import fold


def valid_link(amount, field, value):
    if value is None or amount.amount is None:
        return False
    text = fold(amount.context)
    fee = bool(re.search(r"\b(?:phi|bao hiem|tien coc|khau tru)\b", text))
    name = (field or "").removeprefix("fields.")
    data = value.model_dump() if hasattr(value, "model_dump") else value
    if name in {"principal_stated", "amount_received"}:
        if fee or type(data) is not int:
            return False
        return amount.amount == data
    if not isinstance(data, dict):
        return False
    if name == "prepayment":
        return "truoc han" in text and amount.amount == data.get("fee_amount")
    if name == "interest":
        return (
            not fee
            and bool(re.search(r"lai", text))
            and amount.amount in {data.get("amount"), data.get("total_amount")}
        )
    if name == "repayment":
        if fee:
            return False
        items = data.get("schedule") or []
        if any(
            amount.amount in {i.get("amount"), i.get("principal_part"), i.get("interest_part")}
            for i in items
        ):
            return True
        rule = data.get("rule") or {}
        return amount.amount == rule.get("amount_per_installment")
    return False
