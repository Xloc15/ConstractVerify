"""Khoản nào là chi phí vay (Data_Contracts §8.2) và dòng tiền kịch bản chuẩn (§0.4)."""

from dataclasses import dataclass, field
from datetime import date

from app.contracts.calc import CashFlow, CostItem
from app.contracts.enums import KnownAssumption, MoneyTiming, Party, TriState
from app.contracts.loan import ConfirmedLoanInfo, ConfirmedMoneyItem

RECEIVED_GAP_COUNTED = "RECEIVED_GAP_COUNTED"
"""Chênh lệch gốc/thực nhận chưa giải thích (người dùng đã chấp nhận cảnh báo I2)."""

GAP_REF = "fields.amount_received"
SCHEDULE_REF = "repayment_schedule"


def ref(item: ConfirmedMoneyItem) -> str:
    return f"money_items[{item.id}]"


@dataclass(frozen=True)
class CostDecision:
    counted: bool
    reason_code: str | None = None
    assumption: str | None = None
    """Giả định chưa chắc chắn → có kịch bản nhạy cảm (§8.3)."""


def decide(item: ConfirmedMoneyItem) -> CostDecision:
    """§8.2. Không dùng `nature` (gợi ý của LLM) để quyết định.

    Khoản không tính cũng có `reason_code` (EXCLUDED_*) để giải thích vì sao bị loại.
    """
    if item.payer is not Party.BORROWER:
        return CostDecision(False, "EXCLUDED_NOT_PAID_BY_BORROWER")
    if item.refundable is TriState.YES:
        return CostDecision(False, "EXCLUDED_REFUNDABLE")
    if item.timing is MoneyTiming.ON_EVENT:
        return CostDecision(False, "EXCLUDED_ON_EVENT")
    refund_unclear = item.refundable is TriState.UNCLEAR
    if item.payee is Party.LENDER:
        if refund_unclear:
            return CostDecision(
                True,
                "PAID_TO_LENDER_REFUND_UNCLEAR",
                KnownAssumption.REFUNDABLE_UNCLEAR_COUNTED,
            )
        return CostDecision(True, "PAID_TO_LENDER")
    if item.payee is Party.THIRD_PARTY:
        flags = {item.mandatory, item.payee_designated_by_lender or TriState.UNCLEAR}
        if TriState.NO in flags:
            return CostDecision(False, "EXCLUDED_THIRD_PARTY_OPTIONAL")
        if flags == {TriState.YES}:
            return CostDecision(
                True,
                "THIRD_PARTY_MANDATORY",
                KnownAssumption.REFUNDABLE_UNCLEAR_COUNTED if refund_unclear else None,
            )
        return CostDecision(
            True, "THIRD_PARTY_UNCERTAIN", KnownAssumption.THIRD_PARTY_FEE_UNCERTAIN
        )
    return CostDecision(False, "EXCLUDED_PAYEE_NOT_LENDER")


def total_amount(item: ConfirmedMoneyItem) -> int:
    return item.amount * max(len(item.dates), 1)


@dataclass
class Scenario:
    """Một kịch bản tính. `excluded`: các ref coi như KHÔNG phải chi phí (kịch bản nhạy cảm)."""

    received: int
    start: date
    cashflows: list[CashFlow] = field(default_factory=list)
    payments: list[tuple[date, int]] = field(default_factory=list)
    cost_items: list[CostItem] = field(default_factory=list)
    excluded_items: list[CostItem] = field(default_factory=list)
    """Khoản không phải chi phí theo §8.2 (không gồm khoản chỉ bị loại trong kịch bản nhạy cảm)."""
    total_paid: int = 0
    total_cost: int = 0


def build(confirmed: ConfirmedLoanInfo, excluded: frozenset[str] = frozenset()) -> Scenario:
    """Yêu cầu đủ trường bắt buộc (service kiểm trước)."""
    stated = confirmed.principal_stated.value
    received = confirmed.amount_received.value
    start = confirmed.disbursement_date.value
    schedule = confirmed.repayment_schedule.items

    deducted = [m for m in confirmed.money_items if m.deducted_from_disbursement]
    others = [m for m in confirmed.money_items if not m.deducted_from_disbursement]
    # Khoản khấu trừ KHÔNG phải chi phí (hoàn lại, bên thứ ba tự chọn, hoặc bị loại trong kịch
    # bản nhạy cảm): bên vay coi như đã nhận giá trị đó → cộng lại vào tiền thực nhận hiệu dụng.
    gap = max(stated - received - sum(total_amount(m) for m in deducted), 0)
    effective = received
    if GAP_REF in excluded:
        effective += gap
    cost_items: list[CostItem] = []
    excluded_items: list[CostItem] = []

    def exclude(item: ConfirmedMoneyItem, decision: CostDecision) -> None:
        if not decision.counted:
            excluded_items.append(
                CostItem(
                    ref=ref(item), amount_total=total_amount(item), reason_code=decision.reason_code
                )
            )

    for item in deducted:
        decision = decide(item)
        if decision.counted and ref(item) not in excluded:
            cost_items.append(
                CostItem(
                    ref=ref(item),
                    amount_total=total_amount(item),
                    reason_code="DEDUCTED_AT_DISBURSEMENT",
                )
            )
        else:
            exclude(item, decision)
            effective += total_amount(item)

    scenario = Scenario(received=effective, start=start)
    scenario.cashflows.append(
        CashFlow(date=start, amount=-effective, kind="disbursement", ref=GAP_REF)
    )
    for index, line in enumerate(schedule):
        scenario.payments.append((line.due, line.amount))
        scenario.cashflows.append(
            CashFlow(
                date=line.due, amount=line.amount, kind="repayment", ref=f"{SCHEDULE_REF}[{index}]"
            )
        )
    for item in others:
        decision = decide(item)
        if not decision.counted or ref(item) in excluded:
            exclude(item, decision)
            continue
        for day in item.dates:
            scenario.payments.append((day, item.amount))
            scenario.cashflows.append(
                CashFlow(date=day, amount=item.amount, kind="fee", ref=ref(item))
            )
        cost_items.append(
            CostItem(
                ref=ref(item), amount_total=total_amount(item), reason_code=decision.reason_code
            )
        )
    scenario.cashflows.sort(key=lambda c: (c.date, c.kind != "disbursement"))

    schedule_total = sum(line.amount for line in schedule)
    above = schedule_total - stated
    head = []
    if above > 0:
        head.append(
            CostItem(ref=SCHEDULE_REF, amount_total=above, reason_code="SCHEDULE_ABOVE_RECEIVED")
        )
    if gap > 0 and GAP_REF not in excluded:
        head.append(CostItem(ref=GAP_REF, amount_total=gap, reason_code="RECEIVED_GAP"))
    scenario.cost_items = head + cost_items
    scenario.excluded_items = excluded_items
    scenario.total_paid = sum(amount for _, amount in scenario.payments)
    scenario.total_cost = scenario.total_paid - effective
    return scenario


def uncertain(confirmed: ConfirmedLoanInfo) -> list[tuple[str, str, dict]]:
    """Các giả định chưa chắc: (assumption_code, ref, detail_params)."""
    out = []
    for item in confirmed.money_items:
        decision = decide(item)
        if decision.counted and decision.assumption:
            out.append(
                (
                    decision.assumption,
                    ref(item),
                    {"label": item.label, "amount_vnd": total_amount(item), "ref": ref(item)},
                )
            )
    gap_flagged = any(u.field == GAP_REF and not u.blocks_calculation for u in confirmed.unresolved)
    if gap_flagged:
        deducted = sum(
            total_amount(m) for m in confirmed.money_items if m.deducted_from_disbursement
        )
        gap = (confirmed.principal_stated.value or 0) - (confirmed.amount_received.value or 0)
        gap -= deducted
        if gap > 0:
            out.append((RECEIVED_GAP_COUNTED, GAP_REF, {"gap_vnd": gap, "ref": GAP_REF}))
    return out
