import logging
from typing import Any

from pydantic import Field, ValidationInfo, model_validator

from app.contracts.base import ContractModel
from app.contracts.extraction import Clause, Document, Fields, MoneyItem, Parties, Signal

log = logging.getLogger(__name__)

_STATUSES = {"found", "not_stated", "unreadable", "ambiguous"}
_EMPTY = {"value": None, "raw_text": None, "evidence": None}


def _repair_field(d: dict) -> bool:
    """Sửa mâu thuẫn status/giá trị của một FieldValue theo hướng an toàn. True nếu có sửa.

    Không bao giờ nâng độ tin cậy: thiếu bằng chứng thì hạ về not_stated để người dùng tự điền
    ở bước Confirm (không đoán số).
    """
    status = d.get("status")
    evidence = d.get("evidence")
    quote = evidence.get("quote") if isinstance(evidence, dict) else None
    if status in ("found", "ambiguous") and d.get("raw_text") is None and quote:
        d["raw_text"] = quote
    if status == "found" and (d.get("value") is None or d.get("raw_text") is None or not evidence):
        d.update(status="not_stated", **_EMPTY)
        return True
    if status == "ambiguous" and (d.get("raw_text") is None or not evidence):
        d.update(status="not_stated", **_EMPTY)
        return True
    if status == "unreadable" and (d.get("value") is not None or not evidence):
        if evidence:
            d["value"] = None
        else:
            d.update(status="not_stated", **_EMPTY)
        return True
    if status == "not_stated" and any(d.get(k) is not None for k in _EMPTY):
        d.update(_EMPTY)
        return True
    return False


def _walk(node: Any) -> int:
    fixed = 0
    if isinstance(node, dict):
        if (
            isinstance(node.get("status"), str)
            and node.get("status") in _STATUSES
            and {"value", "raw_text", "evidence"} & node.keys()
        ):
            fixed += _repair_field(node)
        # MoneyItem: "người nhận do bên cho vay chỉ định" chỉ có nghĩa khi người nhận là bên thứ ba.
        if (
            "payee" in node
            and node.get("payee") != "third_party"
            and node.get("payee_designated_by_lender") is not None
        ):
            node["payee_designated_by_lender"] = None
            fixed += 1
        for child in node.values():
            fixed += _walk(child)
    elif isinstance(node, list):
        for child in node:
            fixed += _walk(child)
    return fixed


class VisionExtraction(ContractModel):
    document: Document
    parties: Parties
    fields: Fields
    money_items: list[MoneyItem] = Field(default_factory=list)
    clauses: list[Clause]
    contract_type_signals: list[Signal] = Field(default_factory=list)

    @model_validator(mode="before")
    @classmethod
    def _repair_status(cls, data: Any, info: ValidationInfo) -> Any:
        """LLM hay ghi status lệch với giá trị (vd. not_stated mà vẫn điền value).

        Sửa trước khi validate thay vì bắt LLM làm lại; chỉ sửa theo hướng an toàn.
        """
        if isinstance(data, dict) and (info.context or {}).get("repair_status", True):
            fixed = _walk(data)
            if fixed:
                log.info("extraction: tự sửa %d trường lệch status", fixed)
        return data
