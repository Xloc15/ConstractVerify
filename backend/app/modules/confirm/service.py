"""Cửa vào duy nhất của module `confirm` (người làm: Hưng).

Chữ ký hàm: docs/ConstractVerify_Phan_cong.md §3.2. File nội bộ của module do người làm tự quyết.
"""

import re
from decimal import ROUND_HALF_UP, Decimal

from app.contracts.classification import Classification
from app.contracts.errors import AppError
from app.contracts.extraction import ExtractionResult, MoneyItem, Repayment, ScheduleItem
from app.contracts.loan import (
    ConfirmEdits,
    ConfirmedLoanInfo,
    ConfirmedMoneyItem,
    UnresolvedField,
)

from .linking import valid_link
from .provenance import attach, selected
from .review import build as review_view
from .schedule import advance, expand
from .validation import checked_overrides


def _missing_reason(extraction: ExtractionResult, name: str) -> str:
    """Lý do thiếu (MissingReason) theo trạng thái lúc trích xuất; đã `found` mà vẫn thiếu
    (vd người dùng xóa giá trị) thì coi là `not_stated`."""
    status = getattr(extraction.fields, name).status
    return "not_stated" if status == "found" else status


def run(
    extraction: ExtractionResult,
    classification: Classification,
    edits: ConfirmEdits,
    previous: ConfirmedLoanInfo | None,
    *,
    preview: bool = False,
):
    if edits.extraction_id != extraction.extraction_id or (
        previous and previous.extraction_id != extraction.extraction_id
    ):
        raise AppError("CONFIRM_EXTRACTION_STALE", "Dữ liệu trích xuất đã thay đổi. Hãy tải lại.")
    if edits.based_on_version != (previous.version if previous else None):
        raise AppError("CONFIRM_VERSION_CONFLICT", "Một bản xác nhận mới hơn đã được lưu.")
    if classification.scope == "out_of_scope":
        raise AppError("CONFIRM_OUT_OF_SCOPE", "Hợp đồng ngoài phạm vi MVP.")
    if edits.lender_kind is not None and edits.lender_kind != classification.lender_kind_user:
        raise AppError("CONFIRM_RECLASSIFY_REQUIRED", "Pipeline cần phân loại lại bên cho vay.")
    if preview:
        overrides, invalid = {}, []
        for path, value in edits.field_overrides.items():
            try:
                overrides.update(checked_overrides({path: value}))
            except AppError as exc:
                invalid.append({"field": path, "code": exc.code, "message": exc.message_vi})
    else:
        overrides = checked_overrides(edits.field_overrides)
        invalid = []
    view = review_view(extraction, edits, previous, overrides)
    view.classification_hash = classification.input_hash
    view.scope_explanations = list(classification.reason_explanations)
    view.scope = classification.scope
    view.issues.extend(invalid)
    if preview:
        from app.contracts.vn_money import parse_money

        words = overrides.get("principal_in_words", extraction.fields.principal_in_words.value)
        principal = overrides.get(
            "principal_stated",
            previous.principal_stated.value
            if previous
            else extraction.fields.principal_stated.value,
        )
        if words and principal is not None:
            try:
                if parse_money(words) != principal:
                    view.issues.append(
                        {
                            "field": "fields.principal_in_words",
                            "message": (
                                "Số tiền bằng chữ chưa khớp gốc ghi giấy. "
                                "Đối chiếu và sửa theo bản gốc."
                            ),
                        }
                    )
            except ValueError:
                view.issues.append(
                    {
                        "field": "fields.principal_in_words",
                        "message": (
                            "Chưa đọc được số tiền bằng chữ. "
                            "Đối chiếu và sửa, hoặc để trống khi chưa xác định."
                        ),
                    }
                )
        try:
            run(
                extraction,
                classification,
                edits.model_copy(update={"review_required": False}),
                previous,
            )
        except AppError as exc:
            if exc.code == "CONFIRM_DERIVED_REQUIRED":
                view.derived = exc.detail
                view.pending = list(dict.fromkeys(view.pending + list(exc.detail["fields"])))
                view.pending_count = len(view.pending)
            elif exc.code == "CONFIRM_ACK_REQUIRED":
                view.warning = exc.detail["warning"]
            elif not (
                exc.detail.get("field")
                and any(issue.get("field") == exc.detail["field"] for issue in view.issues)
            ):
                view.issues.append({"code": exc.code, "message": exc.message_vi, **exc.detail})
        return view
    if edits.review_required and view.pending_count:
        raise AppError(
            "CONFIRM_REVIEW_REQUIRED", "Còn mục cần bạn xác nhận.", view.model_dump(mode="json")
        )
    values, sources = {}, {}
    for name in type(extraction.fields).model_fields:
        values[name], sources[name] = selected(extraction, previous, overrides, name)
    schedule_anchor_changed = (
        previous is not None
        and previous.repayment_schedule.source == "derived"
        and "disbursement_date" in overrides
        and values["disbursement_date"] != previous.disbursement_date.value
        and "repayment" not in overrides
    )
    if schedule_anchor_changed:
        # Confirmed schedule cannot reconstruct a user-edited rule. Require its explicit review.
        raise AppError(
            "CONFIRM_FIELD_INVALID",
            "Ngày giải ngân đã đổi. Hãy nhập và xác nhận lại quy tắc/lịch trả đã suy ra.",
            {"field": "fields.repayment"},
        )
    if previous and "repayment" not in overrides and previous.repayment_schedule.items:
        values["repayment"] = Repayment(
            schedule=[
                ScheduleItem(**item.model_dump()) for item in previous.repayment_schedule.items
            ]
        )
        sources["repayment"] = previous.repayment_schedule.source
    unresolved = []
    # The current ConfirmedLoanInfo has one receipt date, so it cannot faithfully
    # represent multiple disbursements. Never silently flatten a documented plan.
    for fact in extraction.source_facts:
        if fact.field != "disbursement_plan":
            continue
        from app.contracts.source_text import fold

        text = fold(fact.evidence.quote or "")
        counts = re.findall(r"(?:thanh|giai ngan|giao tien)\s*(\d+)\s*(?:dot|lan)", text)
        if counts and all(int(n) == 1 for n in counts):
            continue
        unresolved.append(
            UnresolvedField(
                field="fields.disbursement_plan", reason="ambiguous", blocks_calculation=True
            )
        )
        break
    items = [item.model_copy(deep=True) for item in extraction.money_items]
    items.extend(
        MoneyItem(**item.model_dump(), id=f"manual_{i + 1}")
        for i, item in enumerate(edits.manual_money_items)
    )
    known_ids = {item.id for item in items}
    if len(known_ids) != len(items):
        raise AppError("CONFIRM_ITEM_INVALID", "Mã khoản tiền bị trùng.")
    supplied_u = {decision.id: decision for decision in edits.unaccounted_decisions}
    if len(supplied_u) != len(edits.unaccounted_decisions) or set(supplied_u) - {
        u.id for u in extraction.unaccounted_amounts
    }:
        raise AppError("CONFIRM_ITEM_INVALID", "Số tiền chưa giải thích không hợp lệ.")
    for amount in extraction.unaccounted_amounts:
        decision = supplied_u.get(amount.id)
        if decision is None:
            unresolved.append(
                UnresolvedField(
                    field=f"unaccounted_amounts[{amount.id}]",
                    reason="ambiguous",
                    blocks_calculation=True,
                )
            )
        elif decision.action == "ignore":
            if not decision.reason.strip():
                raise AppError(
                    "CONFIRM_REASON_REQUIRED",
                    "Ghi lý do khoản này không phải nghĩa vụ trả.",
                    {"field": f"unaccounted_amounts[{amount.id}]"},
                )
        elif decision.action == "part_of_field":
            if decision.field not in {f"fields.{name}" for name in values} or not valid_link(
                amount, decision.field, values[decision.field.removeprefix("fields.")]
            ):
                raise AppError(
                    "CONFIRM_FIELD_INVALID",
                    "Khoản tiền không khớp giá trị hoặc bản chất của trường được chọn. "
                    "Hãy chọn lại hoặc ghi lý do không phải khoản thu.",
                    {"field": f"unaccounted_amounts[{amount.id}]"},
                )
        elif decision.action == "add_as_money_item":
            if decision.money_item is None:
                raise AppError("CONFIRM_ITEM_INVALID", "Thiếu thông tin khoản tiền mới.")
            # money_item không có id (Data_Contracts §6): confirm cấp id mới.
            item = MoneyItem(**dict(decision.money_item), id=f"m_from_{amount.id}")
            clause = next((c for c in extraction.clauses if c.id == amount.clause_id), None)
            if (
                item.evidence.clause_id != amount.clause_id
                or clause is None
                or item.evidence.page not in clause.pages
                or not item.evidence.quote
                or item.evidence.quote not in clause.text
            ):
                raise AppError("CONFIRM_ITEM_INVALID", "Bằng chứng khoản tiền không khớp.")
            items.append(item)
            known_ids.add(item.id)
    decisions = {decision.id: decision for decision in edits.money_item_decisions}
    if len(decisions) != len(edits.money_item_decisions) or set(decisions) - known_ids:
        raise AppError("CONFIRM_ITEM_INVALID", "ID khoản tiền bị trùng hoặc không tồn tại.")
    for item in items:
        decision = decisions.get(item.id)
        if decision is None:
            raise AppError(
                "CONFIRM_ITEM_REQUIRED", "Xác nhận dữ kiện cho từng khoản tiền.", {"item": item.id}
            )
        # Trường null trong decision = giữ giá trị trích xuất (Data_Contracts §6);
        # các kiểm tra bên dưới chạy trên giá trị SAU KHI gộp.
        for name, value in decision.model_dump(exclude={"id", "amount"}, exclude_none=True).items():
            setattr(item, name, value)
        if "unknown" in {item.payer, item.payee} or item.deducted_from_disbursement == "unclear":
            raise AppError(
                "CONFIRM_ITEM_REQUIRED",
                "Cần biết ai trả, ai nhận và có bị khấu trừ không.",
                {"item": item.id},
            )
        if item.payee == "third_party" and item.payee_designated_by_lender is None:
            raise AppError(
                "CONFIRM_ITEM_REQUIRED", "Xác nhận bên nhận có do bên cho vay chỉ định không."
            )
        if item.payee != "third_party":
            item.payee_designated_by_lender = None
        if decision.amount_kind != "percent_of_base" and decision.amount is not None:
            item.amount, item.amount_kind = decision.amount, "fixed"
        if item.deducted_from_disbursement == "yes" and item.timing != "at_disbursement":
            raise AppError("CONFIRM_ITEM_INVALID", "Khoản khấu trừ phải phát sinh khi giải ngân.")
        if item.amount_kind == "percent_of_base":
            if item.percent is None or item.percent_base is None:
                raise AppError(
                    "CONFIRM_ITEM_INVALID",
                    "Khoản phí theo tỷ lệ cần tỷ lệ và cơ sở tính.",
                    {"field": f"money_items[{item.id}]"},
                )
            base = values.get(item.percent_base)
            if isinstance(base, int):
                item.amount = int(
                    (Decimal(base) * item.percent).quantize(Decimal(1), rounding=ROUND_HALF_UP)
                )
                sources[f"money_items[{item.id}].amount"] = "derived"
            else:
                item.amount = None
    principal, received = values["principal_stated"], values["amount_received"]
    deductions = [item for item in items if item.deducted_from_disbursement == "yes"]
    if (
        received is None
        and principal is not None
        and deductions
        and all(item.amount is not None for item in deductions)
    ):
        received = principal - sum(item.amount for item in deductions)
        values["amount_received"] = received
        sources["amount_received"] = "derived"
    if (
        (principal is not None and principal <= 0)
        or (received is not None and received <= 0)
        or (principal is not None and received is not None and received > principal)
    ):
        raise AppError(
            "CONFIRM_RECEIVED_INVALID", "Tiền thực nhận phải dương và không vượt gốc ghi giấy."
        )
    if (
        principal is not None
        and received is not None
        and all(item.amount is not None for item in deductions)
    ):
        if principal - received != sum(item.amount for item in deductions):
            if "RECEIVED_GAP_UNEXPLAINED" not in edits.acknowledged_warnings:
                raise AppError(
                    "CONFIRM_ACK_REQUIRED",
                    "Chênh lệch tiền thực nhận chưa khớp khoản khấu trừ.",
                    {"warning": "RECEIVED_GAP_UNEXPLAINED"},
                )
            # Người dùng đã chấp nhận RECEIVED_GAP_UNEXPLAINED: không chặn tính, nhưng
            # chênh lệch gốc/thực nhận vẫn còn mơ hồ để rule_engine nêu ra.
            unresolved.append(
                UnresolvedField(
                    field="fields.amount_received",
                    reason="ambiguous",
                    blocks_calculation=False,
                )
            )
    if values["prepayment"] is not None:
        from app.contracts.prepayment import normalize_prepayment

        terms = values["prepayment"]
        values["prepayment"] = type(terms).model_validate(normalize_prepayment(terms.model_dump()))
    schedule, derived_schedule = expand(values["repayment"], values["disbursement_date"])
    required_derived = []
    if sources["amount_received"] == "derived" and (
        not previous or received != previous.amount_received.value
    ):
        required_derived.append("fields.amount_received")
    if derived_schedule:
        required_derived.append("repayment_schedule")
    required_derived += [name for name in sources if name.startswith("money_items[")]
    for name in ("principal_stated", "amount_received", "disbursement_date"):
        if values[name] is None:
            unresolved.append(
                UnresolvedField(
                    field=f"fields.{name}",
                    reason=_missing_reason(extraction, name),
                    blocks_calculation=True,
                )
            )
    if not schedule:
        unresolved.append(
            UnresolvedField(
                field="fields.repayment",
                reason=_missing_reason(extraction, "repayment"),
                blocks_calculation=True,
            )
        )
    confirmed_items = []
    for item in items:
        dates = ()
        start = values["disbursement_date"]
        if item.timing == "at_disbursement" and start:
            dates = (start,)
        elif item.timing == "at_maturity" and schedule:
            dates = (schedule[-1].due,)
        elif item.timing == "periodic" and start and item.frequency and item.occurrences:
            if item.occurrences > 10000:
                raise AppError("CONFIRM_SCHEDULE_INVALID", "Tối đa 10.000 kỳ phí.")
            dates = tuple(advance(start, item.frequency, i + 1) for i in range(item.occurrences))
            required_derived.append(f"money_items[{item.id}].dates")
        if item.amount is None or (not dates and item.timing != "on_event"):
            unresolved.append(
                UnresolvedField(
                    field=f"money_items[{item.id}]",
                    reason="ambiguous",
                    blocks_calculation=True,
                )
            )
            continue
        confirmed_items.append(
            ConfirmedMoneyItem(
                id=item.id,
                label=item.label_in_contract,
                amount=item.amount,
                dates=dates,
                payer=item.payer,
                payee=item.payee,
                mandatory=item.mandatory,
                payee_designated_by_lender=item.payee_designated_by_lender,
                refundable=item.refundable,
                deducted_from_disbursement=item.deducted_from_disbursement == "yes",
                timing=item.timing,
                source="derived"
                if f"money_items[{item.id}].amount" in required_derived
                else "user_edited",
            )
        )

    pending = [path for path in required_derived if path not in edits.confirmed_derived]
    if pending:
        raise AppError(
            "CONFIRM_DERIVED_REQUIRED",
            "Xem và xác nhận các giá trị do code suy ra.",
            {
                "fields": pending,
                "amount_received": received,
                "repayment_schedule": [item.model_dump(mode="json") for item in schedule],
                "money_amounts": {
                    item.id: item.amount
                    for item in items
                    if f"money_items[{item.id}].amount" in pending
                },
                "money_dates": {
                    item.id: [d.isoformat() for d in item.dates]
                    for item in confirmed_items
                    if f"money_items[{item.id}].dates" in pending
                },
            },
        )

    def confirmed(name):
        return {
            "value": values[name],
            "source": sources[name],
            "original_status": getattr(extraction.fields, name).status,
            "confirmed": True,
        }

    payload = dict(
        schema_version="1.0",
        version=previous.version + 1 if previous else 1,
        hash="",
        extraction_id=extraction.extraction_id,
        classification_hash=classification.input_hash,
        lender_kind={
            "value": classification.lender_kind,
            "source": "user_edited",
            "original_status": extraction.parties.lender.kind_hint.status,
            "confirmed": True,
        },
        parties_present={
            p: getattr(extraction.parties, p).name.value is not None for p in ("lender", "borrower")
        },
        id_number_present={
            p: getattr(extraction.parties, p).id_number_present for p in ("lender", "borrower")
        },
        principal_stated=confirmed("principal_stated"),
        amount_received=confirmed("amount_received"),
        disbursement_date=confirmed("disbursement_date"),
        term=confirmed("term"),
        stated_interest=confirmed("interest"),
        repayment_schedule={
            "source": "derived" if derived_schedule else sources["repayment"],
            "items": schedule,
        },
        money_items=tuple(confirmed_items),
        late_interest=confirmed("late_interest"),
        breach_penalty=confirmed("breach_penalty"),
        prepayment=confirmed("prepayment"),
        signature_blocks=confirmed("signature_blocks"),
        unresolved=tuple(unresolved),
    )
    result = ConfirmedLoanInfo.model_validate(payload)
    result = result.model_copy(update={"hash": result.compute_hash()})
    return attach(extraction, classification, edits, previous, result)
