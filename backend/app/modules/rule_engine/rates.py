"""Hai đại lượng lãi suất trên Decimal (Data_Contracts §8.4, Rule.md §6.1). Không dùng float."""

from datetime import date
from decimal import ROUND_HALF_UP, Decimal, localcontext

RATE_Q = Decimal("0.000001")
"""Lưu tỷ lệ tới 6 chữ số thập phân (0,0001%). Làm tròn hiển thị ở explain."""

DAYS_PER_YEAR = 365  # actual/365


def q(value: Decimal) -> Decimal:
    return value.quantize(RATE_Q, rounding=ROUND_HALF_UP)


def legal_rate(
    received: int, start: date, payments: list[tuple[date, int]], total_cost: int
) -> tuple[Decimal | None, int]:
    """`simple_on_avg_outstanding_v1`: lãi đơn/năm trên dư nợ bình quân theo ngày.

    Dư nợ bắt đầu bằng tiền thực nhận tại `start`. Mỗi khoản trả trừ vào chi phí chưa trả
    trước, phần còn lại mới trừ vào gốc (PAYMENT_ALLOCATION_COST_FIRST).
    Trả về (legal_rate, Σ dư_nợ × số_ngày). `None` khi không tính được.
    """
    if received <= 0 or not payments:
        return None, 0
    balance, remaining_cost, cursor, balance_days = received, max(total_cost, 0), start, 0
    for day, amount in sorted(payments):
        if day < start:
            raise ValueError("Khoản trả trước ngày nhận tiền")
        balance_days += balance * (day - cursor).days
        cursor = day
        to_cost = min(amount, remaining_cost)
        remaining_cost -= to_cost
        balance = max(balance - (amount - to_cost), 0)
    if balance_days <= 0:
        return None, 0
    if total_cost <= 0:
        return Decimal(0), balance_days
    with localcontext() as ctx:
        ctx.prec = 40
        rate = Decimal(total_cost) * DAYS_PER_YEAR / Decimal(balance_days)
    return q(rate), balance_days


def sign_changes(flows: list[tuple[date, int]]) -> int:
    by_day: dict[date, int] = {}
    for day, amount in flows:
        by_day[day] = by_day.get(day, 0) + amount
    signs = [a > 0 for _, a in sorted(by_day.items()) if a != 0]
    return sum(1 for a, b in zip(signs, signs[1:], strict=False) if a != b)


def xirr_daily(flows: list[tuple[date, int]], iterations: int = 200) -> Decimal | None:
    """IRR theo ngày thực bằng chia đôi khoảng trên Decimal.

    Chỉ khi dòng tiền đổi dấu đúng 1 lần.
    """
    if not flows or sign_changes(flows) != 1:
        return None
    start = min(d for d, _ in flows)
    points = [((d - start).days, Decimal(a)) for d, a in flows]
    with localcontext() as ctx:
        ctx.prec = 40

        def npv(r: Decimal) -> Decimal:
            base = 1 + r
            return sum(a / base**n for n, a in points)

        if npv(Decimal(0)) == 0:
            return Decimal(0)
        lo, hi = Decimal("-0.99"), Decimal("1")
        f_lo, f_hi = npv(lo), npv(hi)
        if f_lo == 0:
            return lo
        if (f_lo > 0) == (f_hi > 0):
            return None
        for _ in range(iterations):
            mid = (lo + hi) / 2
            f_mid = npv(mid)
            if (f_mid > 0) == (f_lo > 0):
                lo, f_lo = mid, f_mid
            else:
                hi = mid
        return (lo + hi) / 2


def economic_rates(daily: Decimal) -> dict[str, Decimal]:
    """Quy lãi ngày ra tháng (danh nghĩa), danh nghĩa/năm và hiệu dụng/năm."""
    with localcontext() as ctx:
        ctx.prec = 40
        growth = (1 + daily).ln()
        monthly = (growth * DAYS_PER_YEAR / 12).exp() - 1
        effective = (growth * DAYS_PER_YEAR).exp() - 1
    return {
        "monthly": q(monthly),
        "nominal_annual": q(monthly * 12),
        "effective_annual": q(effective),
    }
