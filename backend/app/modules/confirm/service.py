"""Cửa vào duy nhất của module `confirm` (người làm: Hưng).

Chữ ký hàm: docs/ConstractVerify_Phan_cong.md §3.2. File nội bộ của module do người làm tự quyết.
"""

from decimal import ROUND_HALF_UP, Decimal

from app.contracts.classification import Classification
from app.contracts.common import Repayment, ScheduleItem
from app.contracts.errors import AppError
from app.contracts.extraction import ExtractionResult
from app.contracts.loan import ConfirmEdits, ConfirmedLoanInfo, ConfirmedMoneyItem, Unresolved

from .hashing import hash_payload
from .schedule import advance, expand
from .validation import checked_overrides


def run(
    extraction: ExtractionResult,
    classification: Classification,
    edits: ConfirmEdits,
    previous: ConfirmedLoanInfo | None,
) -> ConfirmedLoanInfo:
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
    overrides = checked_overrides(edits.field_overrides)
    mapping = {"interest": "stated_interest"}
    values, sources = {}, {}
    for name in type(extraction.fields).model_fields:
        original = getattr(extraction.fields, name)
        prev_name = mapping.get(name, name)
        prev_value = getattr(previous, prev_name, None) if previous else None
        values[name] = overrides.get(
            name,
            prev_value.value
            if prev_value is not None and hasattr(prev_value, "value")
            else original.value,
        )
        sources[name] = (
            "user_edited"
            if name in overrides
            else (
                prev_value.source
                if prev_value is not None and hasattr(prev_value, "source")
                else "extracted"
            )
        )
    if previous and "repayment" not in overrides and previous.repayment_schedule.items:
        values["repayment"] = Repayment(
            schedule=[
                ScheduleItem(**item.model_dump()) for item in previous.repayment_schedule.items
            ]
        )
        sources["repayment"] = previous.repayment_schedule.source
    unresolved = []
    items = [item.model_copy(deep=True) for item in extraction.money_items]
    known_ids = {item.id for item in items}
    supplied_u = {decision.id: decision for decision in edits.unaccounted_decisions}
    if len(supplied_u) != len(edits.unaccounted_decisions) or set(supplied_u) - {
        u.id for u in extraction.unaccounted_amounts
    }:
        raise AppError("CONFIRM_ITEM_INVALID", "Số tiền chưa giải thích không hợp lệ.")
    for amount in extraction.unaccounted_amounts:
        decision = supplied_u.get(amount.id)
        if decision is None:
            unresolved.append(
                Unresolved(
                    field=f"unaccounted_amounts[{amount.id}]",
                    reason="NEEDS_USER_INPUT",
                    blocks_calculation=True,
                )
            )
        elif decision.action == "ignore":
            if not decision.reason.strip():
                raise AppError(
                    "CONFIRM_REASON_REQUIRED", "Ghi lý do khoản này không phải nghĩa vụ trả."
                )
        elif decision.action == "part_of_field":
            if (
                decision.field not in {f"fields.{name}" for name in values}
                or values[decision.field.removeprefix("fields.")] is None
            ):
                raise AppError("CONFIRM_FIELD_INVALID", "Chọn trường đã có giá trị cho khoản tiền.")
        elif decision.action == "add_as_money_item":
            if decision.money_item is None:
                raise AppError("CONFIRM_ITEM_INVALID", "Thiếu thông tin khoản tiền mới.")
            item = decision.money_item.model_copy(update={"id": f"m_from_{amount.id}"})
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
        if (
            "unknown" in {decision.payer, decision.payee}
            or decision.deducted_from_disbursement == "unclear"
        ):
            raise AppError(
                "CONFIRM_ITEM_REQUIRED",
                "Cần biết ai trả, ai nhận và có bị khấu trừ không.",
                {"item": item.id},
            )
        if decision.payee == "third_party" and decision.payee_designated_by_lender is None:
            raise AppError(
                "CONFIRM_ITEM_REQUIRED", "Xác nhận bên nhận có do bên cho vay chỉ định không."
            )
        for name, value in decision.model_dump(exclude={"id", "amount"}).items():
            setattr(item, name, value)
        if decision.amount is not None:
            item.amount, item.amount_kind = decision.amount, "fixed"
        if item.deducted_from_disbursement == "yes" and item.timing != "at_disbursement":
            raise AppError("CONFIRM_ITEM_INVALID", "Khoản khấu trừ phải phát sinh khi giải ngân.")
        if item.amount_kind == "percent_of_base":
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
            unresolved.append(
                Unresolved(
                    field="amount_received",
                    reason="RECEIVED_GAP_UNEXPLAINED",
                    blocks_calculation=False,
                )
            )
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
                Unresolved(field=name, reason="NEEDS_USER_INPUT", blocks_calculation=True)
            )
    if not schedule:
        unresolved.append(
            Unresolved(
                field="repayment_schedule", reason="NEEDS_USER_INPUT", blocks_calculation=True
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
            dates = tuple(advance(start, item.frequency, i + 1) for i in range(item.occurrences))
            required_derived.append(f"money_items[{item.id}].dates")
        if item.amount is None or (not dates and item.timing != "on_event"):
            unresolved.append(
                Unresolved(
                    field=f"money_items[{item.id}]",
                    reason="NEEDS_USER_INPUT",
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
    return result.model_copy(update={"hash": hash_payload(result.model_dump(mode="json"))})
