from app.contracts.confirmation import ConfirmView, ReviewItem

from .linking import valid_link
from .provenance import field_explanation, selected

CORE = ("principal_stated", "amount_received", "disbursement_date", "interest", "repayment")


def build(extraction, edits, previous, overrides):
    fields = []
    issues = []
    for name in CORE:
        original = getattr(extraction.fields, name)
        path = f"fields.{name}"
        value, source = selected(extraction, previous, overrides, name)
        fields.append(
            ReviewItem(
                path=path,
                value=value,
                status=original.status,
                data_state=original.data_state,
                source=source,
                explanation=field_explanation(extraction, name, value, source),
                page=original.evidence.page if original.evidence else None,
                quote=original.evidence.quote if original.evidence else original.raw_text,
                confidence=original.confidence,
                confirmed=path in edits.confirmed_fields,
            )
        )
    pending = [f.path for f in fields if not f.confirmed]
    items = {m.id: m for m in extraction.money_items}
    items.update({f"manual_{i + 1}": item for i, item in enumerate(edits.manual_money_items)})
    resolved = {d.id: d for d in edits.unaccounted_decisions}
    for u in extraction.unaccounted_amounts:
        d = resolved.get(u.id)
        valid = d is not None
        if d and d.action == "ignore":
            valid = bool(d.reason.strip())
        elif d and d.action == "part_of_field":
            name = (d.field or "").removeprefix("fields.")
            valid = name in type(extraction.fields).model_fields and valid_link(
                u, d.field, selected(extraction, previous, overrides, name)[0]
            )
        elif d and d.money_item:
            items[f"m_from_{u.id}"] = d.money_item
        if not valid:
            path = f"unaccounted_amounts[{u.id}]"
            pending.append(path)
            if d is None:
                message = "Chọn cách xử lý; nếu liên kết, hãy chọn thêm số liệu chứa khoản này."
            elif d.action == "ignore":
                message = "Nhập lý do khoản này không phải tiền phải trả."
            else:
                message = "Số tiền hoặc bản chất không khớp số liệu đã chọn. Đối chiếu và chọn lại."
            if u.amount == 0:
                message += (
                    " Nếu nguồn ghi phí bằng 0, chọn Không phải tiền phải trả và ghi lý do; "
                    "không gán vào tiền gốc hoặc tiền thực nhận."
                )
            candidates = [
                f"fields.{name}"
                for name in (*CORE, "prepayment")
                if valid_link(
                    u, f"fields.{name}", selected(extraction, previous, overrides, name)[0]
                )
            ]
            issues.append(
                {
                    "field": path,
                    "message": f"Khoản {u.id}: {message}",
                    "candidate_fields": candidates,
                }
            )
    decisions = {d.id: d for d in edits.money_item_decisions}
    for key, item in items.items():
        d = decisions.get(key)
        path = f"money_items[{key}]"
        merged = item.model_dump()
        if d:
            merged.update(d.model_dump(exclude_none=True, exclude={"id"}))
        valid = d is not None and path in edits.confirmed_fields
        valid = valid and merged["payer"] != "unknown" and merged["payee"] != "unknown"
        valid = valid and merged["deducted_from_disbursement"] != "unclear"
        valid = valid and (
            merged["payee"] != "third_party" or merged.get("payee_designated_by_lender") is not None
        )
        if not valid:
            pending.append(path)
    additional = [
        field_explanation(extraction, name, *selected(extraction, previous, overrides, name))
        for name in type(extraction.fields).model_fields
        if name not in CORE
    ]
    return ConfirmView(
        extraction_id=extraction.extraction_id,
        based_on_version=previous.version if previous else None,
        pending_count=len(pending),
        pending=pending,
        fields=fields,
        issues=issues,
        additional_explanations=additional,
    )
