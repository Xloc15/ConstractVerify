"""Build code-owned wrappers and IDs; never derive loan amounts or fabricate evidence."""

import json
import re
import unicodedata

from app.contracts.extraction import Fields, MoneyItemData

from .compact_schema import CompactVision
from .diagnostics import ExtractionIssue
from .raw_schema import VisionExtraction
from .value_safety import normalize_rate


def _json(value, path):
    try:
        # Reject NaN/Infinity and duplicate keys instead of accepting ambiguous money data.
        def pairs(items):
            result = {}
            for key, val in items:
                if key in result:
                    raise ValueError("duplicate")
                result[key] = val
            return result

        def constant(_):
            raise ValueError("non-finite")

        return json.loads(value, object_pairs_hook=pairs, parse_constant=constant)
    except (ValueError, TypeError):
        raise ExtractionIssue("invalid_value_json", path) from None


MIN_RELOCATE_CHARS = 12
"""Câu trích ngắn hơn (vd. "đồng") dễ trùng ngẫu nhiên; không tự trỏ lại."""


def relocate_quote(clauses, quote: str) -> tuple[int, str] | None:
    """Tìm câu trích ở clause khác khi model ghi nhầm số clause (lỗi rất hay gặp trên dữ liệu thật).

    Chỉ nhận khi câu trích xuất hiện ở ĐÚNG MỘT clause, cho phép khác biệt khoảng trắng/xuống
    dòng. Trả (số clause, đoạn nguyên văn trong clause) — câu trích luôn lấy từ văn bản, không
    lấy từ model. Không thấy hoặc thấy ở nhiều clause → None (vẫn báo quote_not_substring).
    """
    words = quote.split()
    if len("".join(words)) < MIN_RELOCATE_CHARS:
        return None
    pattern = re.compile(r"\s+".join(re.escape(w) for w in words))
    found = []
    for index, clause in enumerate(clauses, 1):
        matches = list(pattern.finditer(clause.text))
        if len(matches) > 1:
            return None
        if matches:
            found.append((index, matches[0].group(0)))
    return found[0] if len(found) == 1 else None


def evidence(raw, item, path):
    if item.clause > len(raw.clauses):
        raise ExtractionIssue("clause_reference", path)
    clause = raw.clauses[item.clause - 1]
    start, end = getattr(item, "line_start", None), getattr(item, "line_end", None)
    if start is not None or end is not None:
        lines = clause.text.splitlines()
        if start is None or end is None or not 1 <= start <= end <= len(lines):
            raise ExtractionIssue("line_reference", path)
        # Keep continuation lines of a sentence; never jump over a new numbered clause.
        while (
            end < len(lines)
            and end - start < 5
            and not lines[end - 1].rstrip().endswith((".", ";", ":", ")", "]"))
            and not re.match(r"^\s*(?:\d+[.)]|\[)", lines[end])
        ):
            end += 1
        # Model selects existing lines; code, not model, supplies the exact quote.
        item.quote = "\n".join(lines[start - 1 : end])
    if item.quote not in clause.text:
        located = relocate_quote(raw.clauses, item.quote)
        if located is None:
            raise ExtractionIssue("quote_not_substring", path)
        item.clause, item.quote = located
        clause = raw.clauses[item.clause - 1]
    return {
        "page": clause.page,
        "clause_id": f"c{item.clause}",
        "quote": item.quote,
        "bbox": None,
    }


def convert(raw: CompactVision) -> VisionExtraction:
    def absent():
        return {
            "value": None,
            "status": "not_stated",
            "raw_text": None,
            "confidence": None,
            "evidence": None,
        }

    data = {
        "document": {"kind": absent(), "currency": absent(), "title_text": raw.title_text},
        "parties": {
            "lender": {
                "name": absent(),
                "kind_hint": absent(),
                "id_number_present": raw.lender_id_number_present,
            },
            "borrower": {"name": absent(), "id_number_present": raw.borrower_id_number_present},
        },
        "fields": {name: absent() for name in Fields.model_fields},
        "clauses": [
            {"id": f"c{i}", "kind": c.kind, "pages": [c.page], "text": c.text}
            for i, c in enumerate(raw.clauses, 1)
        ],
        "money_items": [],
        "contract_type_signals": [],
    }

    seen = set()
    for item in raw.fields:
        if item.path in seen:
            raise ExtractionIssue("duplicate_field", item.path)
        seen.add(item.path)
        target = data
        keys = item.path.split(".")
        for key in keys[:-1]:
            target = target[key]
        loc = evidence(raw, item, item.path)
        if item.path == "fields.principal_stated" and "giá trị tài sản" in item.quote.lower():
            # Preserve the asset type adjacent to an asset valuation. The
            # same phrase may describe gold/collateral in another contract.
            clause = raw.clauses[item.clause - 1]
            start = clause.text.find(item.quote)
            prefix = clause.text[:start]
            type_line = re.search(r"(?im)^.*loại tài sản[^\n]*\n$", prefix)
            if type_line:
                item.quote = clause.text[type_line.start() : start + len(item.quote)]
                loc["quote"] = item.quote
        value = _json(item.value_json, item.path)
        if item.data_state in {"blank", "not_found", "not_applicable", "unreadable", "conflicting"}:
            # Preserve the explicit unknown state even if provider wraps null in a typed object.
            value = None
            item.status = "unreadable" if item.data_state == "unreadable" else "ambiguous"
        quote_fold = "".join(
            c
            for c in unicodedata.normalize("NFD", item.quote.lower().replace("đ", "d"))
            if not unicodedata.combining(c)
        )
        marker = re.search(r"\[[.\s…_]+\]?|[._]{3,}|…", quote_fold)
        if item.data_state == "blank" and not marker:
            item.data_state = "partial"
        # The signing date and stated asset value are not evidence of actual receipt.
        receipt_words = r"thuc nhan|thc nhn|nhan du|nhn du|giai ngan|gii ngan|tien nhan|tin nhn"
        transfer_words = r"giao|nhan|nhn|chuyen|chuyn|giai ngan|gii ngan"
        if (
            item.path == "fields.amount_received"
            and value is None
            and not re.search(receipt_words, quote_fold)
        ) or (
            item.path == "fields.disbursement_date"
            and value is None
            and not re.search(transfer_words, quote_fold)
        ):
            continue
        if item.path == "fields.prepayment" and isinstance(value, dict):
            from app.contracts.prepayment import normalize_prepayment

            prior_fee = value.get("fee_kind")
            value = normalize_prepayment(value, item.quote)
            if prior_fee == "none" and value.get("fee_kind") == "unknown":
                item.status, item.data_state = "ambiguous", "partial"
            if (
                value.get("allowed") != "no"
                and value.get("fee_kind") == "none"
                and not re.search(
                    r"(?:khong|mien)\s+(?:thu\s+)?phi|"
                    r"phi[^.;]{0,70}(?:bang|la|:)\s*0\s*(?:dong|d\b|%)",
                    quote_fold,
                )
                and value.get("fee_amount") != 0
                and str(value.get("fee_rate")) not in {"0", "0.0"}
            ):
                value["fee_kind"] = "unknown"
                item.status, item.data_state = "ambiguous", "partial"
            notice = re.search(r"(?:truoc|truc)\s+(\d{1,3})\s+ngay", quote_fold)
            if notice and value.get("notice_days") is None:
                value["notice_days"] = int(notice.group(1))
        value = normalize_rate(value, item.path, quote_fold)
        # A numeric value cannot come from a visibly empty slot or a legal ceiling note.
        if item.path in {
            "fields.principal_stated",
            "fields.interest",
            "fields.term",
            "fields.disbursement_date",
        }:
            empty_slot = re.search(
                r"(?:lai suat|gia tri|so tien|thoi han|ngay nhan|ngay giai ngan)"
                r"[^\n:]{0,35}:\s*(?:\[[.\s…_]+\]|[._]{3,}|…)",
                quote_fold,
            )
            legal_ceiling = item.path == "fields.interest" and re.search(
                r"khong\s+(?:duoc\s+)?vuot qua", quote_fold
            )
            if legal_ceiling and isinstance(value, dict) and value.get("rate") is not None:
                # An independently stated agreement is not erased by adjacent legal guidance.
                from decimal import Decimal

                agreed = re.findall(
                    r"lai suat(?: vay)?\s*(?:la|:)\s*(\d+(?:[.,]\d+)?)\s*%", quote_fold
                )
                if any(
                    Decimal(n.replace(",", ".")) / 100 == Decimal(str(value["rate"]))
                    for n in agreed
                ):
                    legal_ceiling = False
            if value is not None and (empty_slot or legal_ceiling):
                value = None
                item.status = "ambiguous"
                item.data_state = "blank" if empty_slot else "partial"
        if (
            item.path in {"fields.principal_stated", "fields.amount_received"}
            and type(value) is int
        ):
            from .vn_money import parse_money

            candidates = re.findall(
                r"(?<![\w.])\d+(?:\.\d{3})*(?:,\d+)?\s*(?:ty|trieu|tr|nghin|ngan|k|dong|vnd|d)(?!\w)",
                quote_fold,
            )
            amounts = []
            for candidate in candidates:
                # Folded Vietnamese units are mapped literally before parsing.
                literal = re.sub(r"\btrieu\b", "triệu", candidate)
                literal = re.sub(r"\bnghin\b", "nghìn", literal)
                literal = re.sub(r"\bngan\b", "ngàn", literal)
                literal = re.sub(r"\bty\b", "tỷ", literal)
                literal = re.sub(r"\bdong\b", "đồng", literal)
                literal = re.sub(r"d$", "đ", literal)
                try:
                    amounts.append(parse_money(literal))
                except ValueError:
                    pass
            if amounts and value not in amounts:
                raise ExtractionIssue("money_value_conflict", item.path)
        value = normalize_rate(value, item.path, quote_fold)
        target[keys[-1]] = {
            "value": value,
            "status": item.status,
            "raw_text": item.quote,
            "confidence": None,
            "evidence": loc,
            "data_state": item.data_state,
        }
    for i, item in enumerate(raw.money_items):
        path = f"money_items.{i}"
        value = _json(item.data_json, path)
        if not isinstance(value, dict):
            raise ExtractionIssue("money_object_required", path)
        if set(value) & {"id", "evidence", "raw_text", "confidence"}:
            raise ExtractionIssue("code_owned_field", path)
        checked = MoneyItemData.model_validate(
            {
                **value,
                "raw_text": item.quote,
                "evidence": evidence(raw, item, path),
                "confidence": item.confidence,
            }
        )
        data["money_items"].append({**checked.model_dump(mode="json"), "id": f"m{i + 1}"})
    for i, item in enumerate(raw.signals):
        data["contract_type_signals"].append(
            {"code": item.code, "evidence": evidence(raw, item, f"contract_type_signals.{i}")}
        )
    return VisionExtraction.model_validate(data, context={"repair_status": False})


def value_guide():
    """Value-only schema stays in instructions; no repeated FieldValue in remote grammar."""
    schema = VisionExtraction.model_json_schema()
    defs = schema["$defs"]
    guide = {}
    for prefix, name in [
        ("fields", "Fields"),
        ("document", "Document"),
        ("parties.lender", "LenderParty"),
        ("parties.borrower", "BorrowerParty"),
    ]:
        for key, value in defs[name]["properties"].items():
            ref = value.get("$ref", "").split("/")[-1]
            if ref in defs and "status" in defs[ref].get("properties", {}):
                guide[f"{prefix}.{key}"] = defs[ref]["properties"]["value"]
    money = {
        k: v
        for k, v in defs["MoneyItem"]["properties"].items()
        if k not in {"id", "evidence", "raw_text", "confidence"}
    }
    # Send only value dependencies. Full DTO definitions reintroduce wrappers/IDs
    # and tempt the model to put code-owned fields inside data_json.
    required_defs = {}

    def collect(node):
        if isinstance(node, dict):
            ref = node.get("$ref", "").removeprefix("#/$defs/")
            if ref in defs and ref not in required_defs:
                required_defs[ref] = defs[ref]
                collect(defs[ref])
            for child in node.values():
                collect(child)
        elif isinstance(node, list):
            for child in node:
                collect(child)

    collect(guide)
    collect(money)
    return {"field_values": guide, "$defs": required_defs, "money_item": money}
