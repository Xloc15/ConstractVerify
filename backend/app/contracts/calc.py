"""Module rule_engine: CalculationResult (Data_Contracts §8).

Thuần code. Mọi con số hiển thị cho người dùng phải truy được về object này
hoặc `ConfirmedLoanInfo`.
"""

from typing import Any

from app.contracts.base import SCHEMA_VERSION, FrozenContractModel, SchemaVersion
from app.contracts.common import Date, Money, Path, Rate, SignedMoney
from app.contracts.enums import CalcStatus, CashFlowKind, PeriodUnit, RateZone

AssumptionCode = str
"""Danh sách mở (§1.2). Mã đã biết: `enums.KnownAssumption`."""


class CashFlow(FrozenContractModel):
    date: Date
    amount: SignedMoney
    """Nhìn từ BÊN CHO VAY: giải ngân âm, bên vay trả dương."""
    kind: CashFlowKind
    ref: Path


class CostItem(FrozenContractModel):
    ref: Path
    amount_total: Money
    reason_code: str


class Sensitivity(FrozenContractModel):
    """Kết quả tính lại khi đảo ngược MỘT giả định (§8.3)."""

    assumption_code: AssumptionCode
    refs: tuple[Path, ...]
    legal_rate: Rate
    rate_zone: RateZone


class LegalRate(FrozenContractModel):
    """Đại lượng DUY NHẤT để so ngưỡng (§8.4)."""

    value: Rate | None
    """null khi không tính được (thiếu trường bắt buộc)."""
    formula_id: str
    """Hiện tại: `simple_on_avg_outstanding_v1`."""
    day_count: str
    """Quy ước đếm ngày, ví dụ `actual/365`."""


class PeriodicRate(FrozenContractModel):
    rate: Rate
    unit: PeriodUnit


class EconomicRate(FrozenContractModel):
    """IRR, chỉ để giải thích, không dùng so ngưỡng."""

    periodic: PeriodicRate
    nominal_annual: Rate
    effective_annual: Rate


class Assumption(FrozenContractModel):
    code: AssumptionCode
    detail_params: dict[str, Any] = {}
    """Tham số để điền vào câu template. Không sửa sau khi tạo."""


class CalculationResult(FrozenContractModel):
    schema_version: SchemaVersion = SCHEMA_VERSION
    input_hash: str
    """= ConfirmedLoanInfo.hash"""
    status: CalcStatus
    cashflows: tuple[CashFlow, ...] = ()
    cost_items: tuple[CostItem, ...] = ()
    excluded_items: tuple[CostItem, ...] = ()
    """Khoản tiền KHÔNG tính vào chi phí vay, kèm `reason_code` EXCLUDED_* (XAI, A3).
    Không tham gia phép tính; chỉ để giải thích vì sao khoản đó bị loại."""
    total_paid: Money
    total_cost: Money
    legal_rate: LegalRate
    economic_rate: EconomicRate | None = None
    cap_multiple: Rate | None = None
    """legal_rate gấp bao nhiêu lần trần 20%."""
    rate_zone: RateZone
    zone_depends_on: tuple[AssumptionCode, ...] = ()
    """Khác rỗng → finding về lãi không vượt quá ⚠️ (§8.3, §9.2)."""
    sensitivity: tuple[Sensitivity, ...] = ()
    assumptions: tuple[Assumption, ...] = ()
