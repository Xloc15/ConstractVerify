"""Các check phát Finding (nguồn rule_engine). Mỗi check gắn rule_id trong rules.yaml."""

from decimal import Decimal

from app.contracts.calc import CalculationResult
from app.contracts.classification import Classification
from app.contracts.enums import (
    Action,
    AmountBase,
    FindingType,
    InterestKind,
    PenaltyKind,
    PeriodUnit,
    PrepaymentFeeKind,
    RateZone,
    Scope,
    Severity,
    TriState,
)
from app.contracts.finding import Finding, TraceStep
from app.contracts.loan import ConfirmedLoanInfo
from app.platform.knowledge.models import RuleDef, RuleSetDef

from .zones import Thresholds

PER_YEAR = {
    PeriodUnit.DAY: Decimal(365),
    # Cùng quy ước actual/365 với rates.py: 365/7 ≈ 52,14 tuần, không làm tròn thành 52.
    PeriodUnit.WEEK: Decimal(365) / 7,
    PeriodUnit.MONTH: Decimal(12),
    PeriodUnit.YEAR: Decimal(1),
}
RANK = {
    FindingType.INSUFFICIENT_BASIS: 0,
    FindingType.UNFAVORABLE: 1,
    FindingType.LEGAL_RISK: 2,
    FindingType.FRAUD_SIGNAL: 3,
}


def cap_type(value: FindingType, limit: FindingType) -> FindingType:
    return value if RANK[value] <= RANK[limit] else limit


def allowed_type(rule: RuleDef, wanted: FindingType, classification: Classification):
    """⚖️ chỉ từ quy tắc verified và in_scope; quy tắc chưa duyệt bị chặn ở max_type_unverified."""
    if wanted is FindingType.LEGAL_RISK and not (
        rule.verified and classification.scope is Scope.IN_SCOPE
    ):
        wanted = FindingType.UNFAVORABLE
    if not rule.verified:
        wanted = cap_type(wanted, rule.max_type_unverified)
    return wanted


class Emitter:
    def __init__(self, classification: Classification, rule_set: RuleSetDef):
        self.classification = classification
        self.rule_set = rule_set
        self.findings: list[Finding] = []

    def emit(
        self,
        rule_id: str,
        wanted: FindingType,
        severity: Severity,
        action: Action,
        params: dict,
        trap_code: str | None = None,
        calc_refs=(),
    ) -> None:
        rule = self.rule_set.rule(rule_id)
        applied = allowed_type(rule, wanted, self.classification)
        # Vết suy luận ghi ngay tại chỗ quyết định: quy tắc nào, đầu vào/ngưỡng nào (params do
        # code tính), và vì sao loại phát hiện bị giới hạn.
        trace = [
            TraceStep(
                code="RULE_TRIGGERED",
                params={
                    "rule_id": rule_id,
                    "rule_verified": str(rule.verified).lower(),
                    "rule_set": self.classification.rule_set.value,
                    **_trace_params(params),
                },
            )
        ]
        if applied is not wanted:
            trace.append(
                TraceStep(
                    code="TYPE_LIMITED",
                    params={
                        "wanted": wanted.value,
                        "applied": applied.value,
                        "reason": "rule_unverified"
                        if not rule.verified
                        else "scope_needs_verification",
                    },
                )
            )
        self.findings.append(
            Finding(
                id=f"fr{len(self.findings) + 1}",
                sources=["rule_engine"],
                type=applied,
                severity=severity,
                trap_code=trap_code,
                rule_id=rule_id,
                calc_refs=list(calc_refs),
                legal_basis=list(rule.source_chunk_ids),
                action=action,
                params=params,
                trace=trace,
            )
        )


def _trace_params(params: dict) -> dict[str, str]:
    """Chỉ giữ giá trị vô hướng hoặc danh sách mã; tất cả thành chuỗi để không mất độ chính xác."""
    out = {}
    for key, value in params.items():
        if isinstance(value, list | tuple):
            out[key] = ",".join(str(v) for v in value)
        elif value is not None and not isinstance(value, dict):
            out[key] = str(value)
    return out


def rate_finding(em: Emitter, calc: CalculationResult, th: Thresholds, days: int) -> None:
    zone = calc.rate_zone
    if zone in (RateZone.WITHIN_CAP, RateZone.NEAR_CAP_BELOW, RateZone.UNKNOWN):
        return
    table = {
        RateZone.NEAR_CAP_ABOVE: (
            "R-RATE-CAP",
            FindingType.UNFAVORABLE,
            Severity.MEDIUM,
            Action.CONSULT_ADVISOR,
        ),
        RateZone.ABOVE_CAP: (
            "R-RATE-CAP",
            FindingType.LEGAL_RISK,
            Severity.HIGH,
            Action.CONSULT_ADVISOR,
        ),
        RateZone.NEAR_CRIMINAL: (
            "R-RATE-CAP",
            FindingType.LEGAL_RISK,
            Severity.HIGH,
            Action.CONSULT_ADVISOR,
        ),
        RateZone.CRIMINAL_LEVEL: (
            "R-CRIMINAL-MULT",
            FindingType.FRAUD_SIGNAL,
            Severity.HIGH,
            Action.DO_NOT_SIGN,
        ),
    }
    rule_id, wanted, severity, action = table[zone]
    # Hạ mức (§9.2): needs_verification hoặc kết luận phụ thuộc giả định → tối đa ⚠️.
    if em.classification.scope is Scope.NEEDS_VERIFICATION or calc.zone_depends_on:
        wanted = cap_type(wanted, FindingType.UNFAVORABLE)
    if calc.zone_depends_on:
        action = Action.ASK_LENDER
    em.emit(
        rule_id,
        wanted,
        severity,
        action,
        {
            "variant": zone.value,
            "legal_rate": str(calc.legal_rate.value),
            "cap_rate": str(th.cap),
            "cap_multiple_x": str(calc.cap_multiple),
            "total_cost_vnd": calc.total_cost,
            "total_paid_vnd": calc.total_paid,
            "amount_received_vnd": -next(
                c.amount for c in calc.cashflows if c.kind == "disbursement"
            ),
            "days": days,
            "depends_on": list(calc.zone_depends_on),
        },
        calc_refs=("legal_rate", "rate_zone", "total_cost", "cap_multiple"),
    )


def principal_gap(em: Emitter, confirmed: ConfirmedLoanInfo) -> None:
    stated, received = confirmed.principal_stated.value, confirmed.amount_received.value
    if stated is None or received is None or received >= stated:
        return
    em.emit(
        "R-PRINCIPAL-GAP",
        FindingType.UNFAVORABLE,
        Severity.MEDIUM,
        Action.ASK_LENDER,
        {
            "principal_stated_vnd": stated,
            "amount_received_vnd": received,
            "gap_vnd": stated - received,
        },
        trap_code="T02",
        calc_refs=("cost_items",),
    )


def annual_in_term(confirmed: ConfirmedLoanInfo) -> Decimal | None:
    """Lãi trong hạn ghi trên hợp đồng, quy ra năm. None nếu hợp đồng không ghi rõ.

    Không dùng `legal_rate` thay thế: lãi thực đã gồm phí nên sẽ đẩy ngưỡng lãi chậm trả lên
    và bỏ sót vi phạm.
    """
    terms = confirmed.stated_interest.value
    if terms is None:
        return None
    if terms.kind is InterestKind.NONE:
        return Decimal(0)
    if terms.period is None:
        return None
    if terms.kind is InterestKind.RATE and terms.rate is not None:
        return terms.rate * PER_YEAR[terms.period]
    if terms.kind is InterestKind.AMOUNT_PER_UNIT and terms.amount is not None:
        return Decimal(terms.amount) / Decimal(terms.per_principal) * PER_YEAR[terms.period]
    return None


def late_interest(em: Emitter, confirmed, calc, th: Thresholds) -> None:
    late = confirmed.late_interest.value
    if late is None or late.kind is not PenaltyKind.RATE or late.period is None:
        return
    late_annual = late.rate * PER_YEAR[late.period]
    multiple = em.rule_set.rule("R-LATE-INTEREST").param("overdue_principal_max_multiple")
    in_term = annual_in_term(confirmed)
    # Không có lãi trong hạn (không ghi, hoặc vay không lãi): chưa có tham số luật đã duyệt cho
    # ca này (BLDS 2015 Đ466 k4 dẫn tới Đ468 k2), tạm so với trần lãi chung. Chờ người có
    # chuyên môn duyệt rules.yaml trước khi đổi ngưỡng (ADR 0002).
    limit = in_term * multiple if in_term else th.cap
    if late_annual <= limit:
        return
    em.emit(
        "R-LATE-INTEREST",
        FindingType.UNFAVORABLE,
        Severity.MEDIUM,
        Action.ASK_LENDER,
        {
            "late_annual_rate": str(late_annual),
            "limit_annual_rate": str(limit),
            "late_rate": str(late.rate),
            "late_period": late.period.value,
        },
        trap_code="T06",
    )


def breach_penalty(em: Emitter, confirmed) -> None:
    penalty, late = confirmed.breach_penalty.value, confirmed.late_interest.value
    if penalty is None:
        return
    variant = None
    if penalty.period is PeriodUnit.DAY:
        variant = "per_day"
    elif late is not None and penalty.base == late.base and penalty.base != AmountBase.UNKNOWN:
        # Hai bên đều "unknown" chỉ có nghĩa là chưa rõ cơ sở tính, không phải cùng một khoản.
        variant = "same_amount"
    if variant:
        em.emit(
            "R-BREACH-PENALTY",
            FindingType.UNFAVORABLE,
            Severity.MEDIUM,
            Action.ASK_LENDER,
            {"variant": variant},
            trap_code="T07",
        )


def prepayment(em: Emitter, confirmed) -> None:
    terms = confirmed.prepayment.value
    if terms is None:
        return
    variant = None
    if terms.allowed is TriState.NO:
        variant = "not_allowed"
    elif terms.fee_kind in (PrepaymentFeeKind.RATE, PrepaymentFeeKind.FIXED_AMOUNT):
        variant = "fee"
    if variant:
        em.emit(
            "R-PREPAYMENT",
            FindingType.UNFAVORABLE,
            Severity.LOW,
            Action.ASK_LENDER,
            {"variant": variant},
            trap_code="T08",
        )


def data_missing(em: Emitter, confirmed) -> None:
    fields = [u.field for u in confirmed.unresolved if u.blocks_calculation]
    if fields:
        em.emit(
            "R-DATA-MISSING",
            FindingType.INSUFFICIENT_BASIS,
            Severity.MEDIUM,
            Action.NONE,
            {"missing_fields": fields},
        )
