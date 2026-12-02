"""Cửa vào duy nhất của module `rule_engine` (người làm: Lộc).

Chữ ký hàm: docs/ConstractVerify_Phan_cong.md §3.2. Thuần code, Decimal, không gọi LLM.
"""

from app.contracts.calc import (
    Assumption,
    CalculationResult,
    EconomicRate,
    LegalRate,
    PeriodicRate,
    Sensitivity,
)
from app.contracts.classification import Classification
from app.contracts.enums import CalcStatus, KnownAssumption, RateZone, ValueSource
from app.contracts.finding import Finding
from app.contracts.loan import ConfirmedLoanInfo
from app.platform.knowledge.models import KnowledgeBase

from . import checks
from .costs import build, uncertain
from .rates import economic_rates, legal_rate, q, xirr_daily
from .zones import Thresholds


def _blocked(confirmed: ConfirmedLoanInfo) -> bool:
    return (
        any(u.blocks_calculation for u in confirmed.unresolved)
        or confirmed.amount_received.value is None
        or confirmed.disbursement_date.value is None
        or confirmed.principal_stated.value is None
        or not confirmed.repayment_schedule.items
    )


def _insufficient(confirmed: ConfirmedLoanInfo, formula: LegalRate) -> CalculationResult:
    paid = sum(i.amount for i in confirmed.repayment_schedule.items)
    received = confirmed.amount_received.value
    return CalculationResult(
        input_hash=confirmed.hash,
        status=CalcStatus.INSUFFICIENT_DATA,
        total_paid=paid,
        total_cost=max(paid - received, 0) if received is not None else 0,
        legal_rate=formula,
        rate_zone=RateZone.UNKNOWN,
    )


def run(
    confirmed: ConfirmedLoanInfo, classification: Classification, kb: KnowledgeBase
) -> tuple[CalculationResult, list[Finding]]:
    if classification.rule_set is None:
        raise ValueError("rule_engine không chạy cho hợp đồng out_of_scope")
    rule_set = kb.rule_set(classification.rule_set.value)
    th = Thresholds(rule_set)
    formula = LegalRate(
        value=None, formula_id=rule_set.legal_rate_formula, day_count=rule_set.day_count
    )
    emitter = checks.Emitter(classification, rule_set)

    if _blocked(confirmed):
        calc = _insufficient(confirmed, formula)
        checks.data_missing(emitter, confirmed)
        checks.principal_gap(emitter, confirmed)
        checks.late_interest(emitter, confirmed, calc, th)
        checks.breach_penalty(emitter, confirmed)
        checks.prepayment(emitter, confirmed)
        return calc, emitter.findings

    # Kịch bản bảo thủ: mọi khoản chưa rõ đều tính là chi phí (§8.3).
    main = build(confirmed)
    rate, _ = legal_rate(main.received, main.start, main.payments, main.total_cost)
    zone = th.zone(rate)
    days = (max(d for d, _ in main.payments) - main.start).days

    assumptions = [Assumption(code=KnownAssumption.PAYMENT_ALLOCATION_COST_FIRST)]
    if (
        confirmed.disbursement_date.source is not ValueSource.EXTRACTED
        and confirmed.disbursement_date.original_status != "found"
    ):
        assumptions.append(Assumption(code=KnownAssumption.DISBURSEMENT_DATE_USER_INPUT))
    if confirmed.repayment_schedule.source is ValueSource.DERIVED:
        assumptions.append(Assumption(code=KnownAssumption.SCHEDULE_DERIVED_FROM_RULE))

    sensitivity, depends = [], []
    for code, ref, params in uncertain(confirmed):
        assumptions.append(Assumption(code=code, detail_params=params))
        alt = build(confirmed, frozenset({ref}))
        alt_rate, _ = legal_rate(alt.received, alt.start, alt.payments, alt.total_cost)
        if alt_rate is None or rate is None:
            continue
        sensitivity.append(
            Sensitivity(
                assumption_code=code, refs=(ref,), legal_rate=alt_rate, rate_zone=th.zone(alt_rate)
            )
        )
        if th.side(alt_rate) != th.side(rate) and code not in depends:
            depends.append(code)

    uncertain_items = uncertain(confirmed)
    if len(uncertain_items) > 1:
        refs = frozenset(ref for _, ref, _ in uncertain_items)
        combined = build(confirmed, refs)
        combined_rate, _ = legal_rate(
            combined.received, combined.start, combined.payments, combined.total_cost
        )
        if combined_rate is not None and rate is not None:
            for code in dict.fromkeys(code for code, _, _ in uncertain_items):
                sensitivity.append(
                    Sensitivity(
                        assumption_code=code,
                        refs=tuple(sorted(refs)),
                        legal_rate=combined_rate,
                        rate_zone=th.zone(combined_rate),
                    )
                )
                if th.side(combined_rate) != th.side(rate) and code not in depends:
                    depends.append(code)

    economic = None
    daily = xirr_daily([(c.date, c.amount) for c in main.cashflows])
    has_adjusted_disbursement = main.received != confirmed.amount_received.value
    if daily is not None and daily >= 0 and not has_adjusted_disbursement:
        rates = economic_rates(daily)
        economic = EconomicRate(
            periodic=PeriodicRate(rate=rates["monthly"], unit="month"),
            nominal_annual=rates["nominal_annual"],
            effective_annual=rates["effective_annual"],
        )

    calc = CalculationResult(
        input_hash=confirmed.hash,
        status=CalcStatus.OK if rate is not None else CalcStatus.ERROR,
        cashflows=tuple(main.cashflows),
        cost_items=tuple(main.cost_items),
        excluded_items=tuple(main.excluded_items),
        total_paid=main.total_paid,
        total_cost=max(main.total_cost, 0),
        legal_rate=formula.model_copy(update={"value": rate}),
        economic_rate=economic,
        cap_multiple=q(rate / th.cap) if rate is not None else None,
        rate_zone=zone,
        zone_depends_on=tuple(depends),
        sensitivity=tuple(sensitivity),
        assumptions=tuple(assumptions),
    )
    checks.rate_finding(emitter, calc, th, days)
    checks.principal_gap(emitter, confirmed)
    checks.late_interest(emitter, confirmed, calc, th)
    checks.breach_penalty(emitter, confirmed)
    checks.prepayment(emitter, confirmed)
    return calc, emitter.findings
