import json
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from app.contracts.classification import Classification
from app.contracts.loan import ConfirmedLoanInfo, ConfirmedMoneyItem
from app.modules.rule_engine.costs import decide
from app.modules.rule_engine.rates import economic_rates, legal_rate, sign_changes, xirr_daily
from app.modules.rule_engine.service import run
from app.modules.rule_engine.zones import Thresholds

CASES = Path(__file__).parents[2] / "fixtures/cases"


def load(case):
    folder = CASES / case
    return (
        ConfirmedLoanInfo.model_validate_json((folder / "confirmed.json").read_text("utf-8")),
        Classification.model_validate_json((folder / "classification.json").read_text("utf-8")),
    )


def test_legal_rate_matches_rule_md_example():
    start = date(2026, 1, 1)
    rate, balance_days = legal_rate(
        8_000_000, start, [(start + timedelta(92), 10_300_000)], 2_300_000
    )
    assert balance_days == 8_000_000 * 92
    assert rate == Decimal("1.140625")


def test_cost_first_allocation_daily():
    """Ví dụ §8.4: thực nhận 8tr, trả 100.000 × 100 ngày → chi phí trước ≈ 150,83%."""
    start = date(2026, 1, 1)
    payments = [(start + timedelta(i), 100_000) for i in range(1, 101)]
    rate, days = legal_rate(8_000_000, start, payments, 2_000_000)
    assert days == 484_000_000
    assert rate == Decimal("1.508264")


def test_xirr_bisection_closed_form():
    start = date(2026, 1, 1)
    daily = xirr_daily([(start, -8_000_000), (start + timedelta(92), 10_300_000)])
    expected = (Decimal("10300000") / Decimal("8000000")) ** (Decimal(1) / 92) - 1
    assert abs(daily - expected) < Decimal("1e-15")
    assert economic_rates(daily)["nominal_annual"] > 1


def test_xirr_requires_single_sign_change():
    d = date(2026, 1, 1)
    assert sign_changes([(d, -1), (d + timedelta(1), 2), (d + timedelta(2), -1)]) == 2
    assert xirr_daily([(d, -1), (d + timedelta(1), 2), (d + timedelta(2), -1)]) is None


@pytest.mark.parametrize(
    "rate,zone",
    [
        ("0.18", "within_cap"),
        ("0.1801", "near_cap_below"),
        ("0.20", "near_cap_below"),
        ("0.2001", "near_cap_above"),
        ("0.22", "near_cap_above"),
        ("0.2201", "above_cap"),
        ("0.8999", "above_cap"),
        ("0.90", "near_criminal"),
        ("1.0999", "near_criminal"),
        ("1.10", "criminal_level"),
        (None, "unknown"),
    ],
)
def test_zone_boundaries(kb, rate, zone):
    th = Thresholds(kb.rule_set("civil_loan"))
    assert th.zone(Decimal(rate) if rate else None) == zone


def item(**kw):
    base = dict(
        id="m1",
        label="phí",
        amount=100,
        dates=(date(2026, 1, 1),),
        payer="borrower",
        payee="lender",
        mandatory="yes",
        payee_designated_by_lender=None,
        refundable="no",
        deducted_from_disbursement=False,
        timing="at_disbursement",
        source="extracted",
    )
    base.update(kw)
    return ConfirmedMoneyItem(**base)


@pytest.mark.parametrize(
    "kw,counted,assumption",
    [
        ({}, True, None),
        ({"refundable": "yes"}, False, None),
        ({"refundable": "unclear"}, True, "REFUNDABLE_UNCLEAR_COUNTED"),
        ({"timing": "on_event"}, False, None),
        ({"payer": "lender", "payee": "borrower"}, False, None),
        ({"payee": "third_party", "payee_designated_by_lender": "yes"}, True, None),
        (
            {"payee": "third_party", "payee_designated_by_lender": "unclear"},
            True,
            "THIRD_PARTY_FEE_UNCERTAIN",
        ),
        (
            {"payee": "third_party", "mandatory": "no", "payee_designated_by_lender": "unclear"},
            False,
            None,
        ),
        ({"payee": "third_party", "payee_designated_by_lender": "no"}, False, None),
    ],
)
def test_cost_decision_table(kw, counted, assumption):
    """Data_Contracts §8.2; nature (gợi ý LLM) không có trong input."""
    decision = decide(item(**kw))
    assert decision.counted is counted and decision.assumption == assumption


def test_missing_data_is_not_zero(kb):
    confirmed, classification = load("case04_missing")
    calc, findings = run(confirmed, classification, kb)
    assert calc.status == "insufficient_data" and calc.legal_rate.value is None
    assert calc.rate_zone == "unknown"
    assert [f.rule_id for f in findings] == ["R-DATA-MISSING"]


def test_unverified_rule_never_legal_risk(kb):
    confirmed, classification = load("case03_daily")
    _, findings = run(confirmed, classification, kb)
    assert findings[0].rule_id == "R-RATE-CAP" and findings[0].type == "unfavorable"


def test_verified_rule_gives_legal_risk_in_scope(kb):
    rule_set = kb.rule_set("civil_loan")
    verified = [
        r.model_copy(
            update={
                "verified": True,
                "verified_by": "x",
                "verified_role": "gv",
                "verified_date": "2026-11-27",
            }
        )
        if r.id == "R-RATE-CAP"
        else r
        for r in rule_set.rules
    ]
    rules = kb.rules.model_copy(
        update={"rule_sets": {"civil_loan": rule_set.model_copy(update={"rules": verified})}}
    )
    kb2 = kb.model_copy(update={"rules": rules})
    confirmed, classification = load("case03_daily")
    _, findings = run(confirmed, classification, kb2)
    assert findings[0].type == "legal_risk"
    needs = classification.model_copy(update={"scope": "needs_verification"})
    _, findings = run(confirmed, needs, kb2)
    assert findings[0].type == "unfavorable"


def test_out_of_scope_is_rejected(kb):
    confirmed, classification = load("case01_clean")
    with pytest.raises(ValueError):
        run(
            confirmed,
            classification.model_copy(update={"scope": "out_of_scope", "rule_set": None}),
            kb,
        )


def test_calc_is_deterministic(kb):
    confirmed, classification = load("case02_deduction")
    a, _ = run(confirmed, classification, kb)
    b, _ = run(confirmed, classification, kb)
    assert a == b and json.loads(a.model_dump_json())["legal_rate"]["value"] == "1.140625"


def _with(confirmed, **fields):
    """Thay `value` của các trường đã xác nhận (model frozen nên phải copy)."""
    update = {}
    for name, value in fields.items():
        update[name] = getattr(confirmed, name).model_copy(update={"value": value})
    return confirmed.model_copy(update=update)


def _emitter(kb, classification):
    from app.modules.rule_engine.checks import Emitter

    return Emitter(classification, kb.rule_set(classification.rule_set.value))


def test_week_period_uses_actual_365():
    from app.modules.rule_engine.checks import PER_YEAR

    assert PER_YEAR["week"] == Decimal(365) / 7


def test_missing_in_term_interest_does_not_fall_back_to_legal_rate(kb):
    """V9: lãi thực (gồm phí) không được dùng làm lãi trong hạn để nâng ngưỡng lãi chậm trả."""
    from app.modules.rule_engine.checks import annual_in_term, late_interest

    confirmed, classification = load("case09_unfavorable_terms")
    no_interest = _with(confirmed, stated_interest=None)
    assert annual_in_term(no_interest) is None
    calc, _ = run(confirmed, classification, kb)
    huge = calc.model_copy(
        update={"legal_rate": calc.legal_rate.model_copy(update={"value": Decimal("5")})}
    )
    em = _emitter(kb, classification)
    th = Thresholds(kb.rule_set(classification.rule_set.value))
    late_interest(em, no_interest, huge, th)  # 0,5%/ngày ≈ 182,5%/năm > trần 20%
    assert [f.rule_id for f in em.findings] == ["R-LATE-INTEREST"]


def test_breach_penalty_unknown_bases_are_not_same_amount(kb):
    """V10: hai cơ sở tính đều chưa rõ không có nghĩa là phạt trùng trên cùng khoản tiền."""
    from app.modules.rule_engine.checks import breach_penalty

    confirmed, classification = load("case09_unfavorable_terms")
    late = confirmed.late_interest.value.model_copy(update={"base": "unknown"})
    penalty = confirmed.breach_penalty.value.model_copy(update={"base": "unknown", "period": None})
    em = _emitter(kb, classification)
    breach_penalty(em, _with(confirmed, late_interest=late, breach_penalty=penalty))
    assert em.findings == []
    known = penalty.model_copy(update={"base": "overdue_amount"})
    breach_penalty(em, _with(confirmed, breach_penalty=known))
    assert [f.params["variant"] for f in em.findings] == ["same_amount"]
