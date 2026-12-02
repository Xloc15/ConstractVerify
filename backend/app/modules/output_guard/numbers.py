"""Tập số được phép xuất hiện trong lời văn và bộ đọc số kiểu Việt Nam (Kien_truc §2 mục 7)."""

from decimal import Decimal, InvalidOperation

from app.contracts.calc import CalculationResult
from app.contracts.loan import ConfirmedLoanInfo
from app.contracts.report import AggregatedResult
from app.platform.knowledge.models import KnowledgeBase
from app.platform.numbers import tokens, unknown_numbers

__all__ = ["allowed_numbers", "tokens", "unknown_numbers"]


def _rate_like(value) -> list[Decimal]:
    d = Decimal(str(value))
    return [d * 100, d]


def allowed_numbers(
    aggregated: AggregatedResult,
    calc: CalculationResult | None,
    confirmed: ConfirmedLoanInfo | None,
    kb: KnowledgeBase,
) -> set[Decimal]:
    values: set[Decimal] = set()

    def add(v):
        if v is None:
            return
        if isinstance(v, bool):
            return
        values.add(abs(Decimal(str(v))))

    for rule_set in kb.rules.rule_sets.values():
        cap = rule_set.rule("R-RATE-CAP").param("max_annual_rate")
        mult = rule_set.rule("R-CRIMINAL-MULT").param("criminal_threshold_multiplier")
        late = rule_set.rule("R-LATE-INTEREST").param("overdue_principal_max_multiple")
        for v in (*_rate_like(cap), *_rate_like(cap * mult), *_rate_like(late), mult):
            add(v)
    if calc is not None:
        for v in (calc.total_paid, calc.total_cost, calc.legal_rate.value, calc.cap_multiple):
            add(v)
        if calc.legal_rate.value is not None:
            values.update(_rate_like(calc.legal_rate.value))
        for flow in calc.cashflows:
            add(flow.amount)
        for item in calc.cost_items:
            add(item.amount_total)
        for s in calc.sensitivity:
            values.update(_rate_like(s.legal_rate))
        if calc.economic_rate:
            e = calc.economic_rate
            for r in (e.periodic.rate, e.nominal_annual, e.effective_annual):
                values.update(_rate_like(r))
        for a in calc.assumptions:
            for v in a.detail_params.values():
                if isinstance(v, int):
                    add(v)
    if confirmed is not None:
        for name in ("principal_stated", "amount_received"):
            add(getattr(confirmed, name).value)
        items = confirmed.repayment_schedule.items
        add(len(items))
        for line in items:
            add(line.amount)
            add(line.principal_part)
            add(line.interest_part)
        if confirmed.disbursement_date.value and items:
            add((items[-1].due - confirmed.disbursement_date.value).days)
        for m in confirmed.money_items:
            add(m.amount)
            add(m.amount * max(len(m.dates), 1))
        if confirmed.term.value:
            add(confirmed.term.value.count)
        for name in ("stated_interest", "late_interest", "breach_penalty"):
            terms = getattr(confirmed, name).value
            if terms is not None and getattr(terms, "rate", None) is not None:
                values.update(_rate_like(terms.rate))
    # Tham số do rule_engine (code) tính và gắn vào finding.
    for finding in aggregated.findings:
        for key, v in finding.params.items():
            if key.endswith("_rate") and v is not None:
                values.update(_rate_like(v))
            elif key.endswith(("_vnd", "_x")) or key == "days":
                add(v)
    for v in aggregated.verdict_reason_params.values():
        try:
            values.update(_rate_like(v))
        except (InvalidOperation, TypeError):
            pass
    return values
