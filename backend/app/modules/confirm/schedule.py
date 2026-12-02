from calendar import monthrange
from datetime import date, timedelta

from app.contracts.errors import AppError
from app.contracts.extraction import Repayment
from app.contracts.loan import ConfirmedScheduleItem


def advance(anchor: date, unit: str, count: int) -> date:
    try:
        return _advance(anchor, unit, count)
    except (ValueError, OverflowError):
        raise AppError("CONFIRM_SCHEDULE_INVALID", "Ngày/kỳ trả vượt phạm vi hỗ trợ.") from None


def _advance(anchor: date, unit: str, count: int) -> date:
    if not 0 <= count <= 10000:
        raise AppError("CONFIRM_SCHEDULE_INVALID", "Số kỳ vượt phạm vi hỗ trợ.")
    if unit in {"day", "week"}:
        return anchor + timedelta(days=count * (7 if unit == "week" else 1))
    months = count * (12 if unit == "year" else 1)
    year, month0 = divmod(anchor.year * 12 + anchor.month - 1 + months, 12)
    return date(year, month0 + 1, min(anchor.day, monthrange(year, month0 + 1)[1]))


def expand(repayment: Repayment | None, disbursed: date | None):
    if repayment is None:
        return (), False
    if repayment.schedule:
        if len(repayment.schedule) > 10000:
            raise AppError("CONFIRM_SCHEDULE_INVALID", "Tối đa 10.000 kỳ trả.")
        if any(item.due is None for item in repayment.schedule):
            return (), False
        items = tuple(ConfirmedScheduleItem(**item.model_dump()) for item in repayment.schedule)
        derived = False
    elif repayment.rule:
        rule = repayment.rule
        if rule.count > 10000:
            raise AppError("CONFIRM_SCHEDULE_INVALID", "Tối đa 10.000 kỳ trả.")
        if rule.amount_per_installment is None or (rule.first_due is None and disbursed is None):
            return (), False
        anchor = rule.first_due or disbursed
        offset = 0 if rule.first_due else 1
        items = tuple(
            ConfirmedScheduleItem(
                due=advance(anchor, rule.frequency, i + offset), amount=rule.amount_per_installment
            )
            for i in range(rule.count)
        )
        derived = True
    else:
        return (), False
    if sum(item.amount for item in items) <= 0:
        raise AppError("CONFIRM_SCHEDULE_INVALID", "Tổng lịch trả phải lớn hơn 0.")
    if any(disbursed and item.due <= disbursed for item in items):
        raise AppError("CONFIRM_SCHEDULE_INVALID", "Ngày trả phải sau ngày giải ngân.")
    if any(a.due > b.due for a, b in zip(items, items[1:], strict=False)):
        raise AppError("CONFIRM_SCHEDULE_INVALID", "Lịch trả phải theo thứ tự ngày.")
    for item in items:
        if (
            item.principal_part is not None
            and item.interest_part is not None
            and item.principal_part + item.interest_part != item.amount
        ):
            raise AppError("CONFIRM_SCHEDULE_INVALID", "Tổng gốc và lãi không khớp kỳ trả.")
    return items, derived
