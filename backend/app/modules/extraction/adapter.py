"""Build code-owned wrappers and IDs; never derive loan amounts or fabricate evidence."""

import json

from app.contracts.extraction import Fields, MoneyItemData

from .compact_schema import CompactVision
from .diagnostics import ExtractionIssue
from .raw_schema import VisionExtraction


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

    def evidence(item, path):
        if item.clause > len(raw.clauses):
            raise ExtractionIssue("clause_reference", path)
        clause = raw.clauses[item.clause - 1]
        if item.quote not in clause.text:
            raise ExtractionIssue("quote_not_substring", path)
        return {
            "page": clause.page,
            "clause_id": f"c{item.clause}",
            "quote": item.quote,
            "bbox": None,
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
        target[keys[-1]] = {
            "value": _json(item.value_json, item.path),
            "status": item.status,
            "raw_text": item.quote,
            "confidence": None,
            "evidence": evidence(item, item.path),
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
                "evidence": evidence(item, path),
                "confidence": item.confidence,
            }
        )
        data["money_items"].append({**checked.model_dump(mode="json"), "id": f"m{i + 1}"})
    for i, item in enumerate(raw.signals):
        data["contract_type_signals"].append(
            {"code": item.code, "evidence": evidence(item, f"contract_type_signals.{i}")}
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
