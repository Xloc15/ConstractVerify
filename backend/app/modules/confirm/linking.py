"""Validate a money occurrence against the meaning and value of its target."""

import re

from app.contracts.source_text import fold


def _local_clause(amount) -> str:
    """Vế câu (giữa các dấu ";") chứa số tiền: từ khóa ở vế khác không quyết định bản chất của nó.

    Ngữ cảnh hiển thị là cả câu; "Số tiền vay 100.000.000 đồng; phí trả trước hạn 1.000.000 đồng"
    không được làm khoản 100 triệu bị coi là phí.
    """
    context = amount.context
    at = context.find(amount.raw_text) if getattr(amount, "raw_text", None) else -1
    if at < 0:
        return context
    left = context.rfind(";", 0, at) + 1
    right = context.find(";", at + len(amount.raw_text))
    return context[left : right if right >= 0 else len(context)]


def valid_link(amount, field, value):
    if value is None or amount.amount is None:
        return False
    text = fold(_local_clause(amount))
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
