"""XAI (A3): vết suy luận và lý do loại khoản phí được code ghi ngay tại chỗ quyết định."""

from pathlib import Path

from app.contracts.classification import Classification
from app.contracts.enums import TriState
from app.contracts.loan import ConfirmedLoanInfo
from app.modules.rule_engine.service import run

CASES = Path(__file__).parents[2] / "fixtures/cases"


def load(case):
    folder = CASES / case
    return (
        ConfirmedLoanInfo.model_validate_json((folder / "confirmed.json").read_text("utf-8")),
        Classification.model_validate_json((folder / "classification.json").read_text("utf-8")),
    )


def test_rule_finding_records_rule_inputs_and_type_limit(kb):
    confirmed, classification = load("case03_daily")
    _, findings = run(confirmed, classification, kb)
    rate = next(f for f in findings if f.rule_id == "R-RATE-CAP")
    first = rate.trace[0]
    assert first.code == "RULE_TRIGGERED"
    assert first.params["rule_id"] == "R-RATE-CAP"
    assert first.params["rule_verified"] == "false"
    assert first.params["rule_set"] == classification.rule_set.value
    # Quy tắc chưa duyệt muốn ⚖️ nhưng bị giữ ở ⚠️: phải ghi rõ lý do.
    limited = [s for s in rate.trace if s.code == "TYPE_LIMITED"]
    assert limited and limited[0].params["reason"] == "rule_unverified"
    assert limited[0].params["applied"] == rate.type.value


def test_trace_params_are_strings_and_match_finding_params(kb):
    confirmed, classification = load("case03_daily")
    _, findings = run(confirmed, classification, kb)
    for finding in findings:
        params = finding.trace[0].params
        assert all(isinstance(v, str) for v in params.values())
        for key, value in finding.params.items():
            if isinstance(value, str | int):
                assert params[key] == str(value)


def test_refundable_item_is_excluded_with_reason(kb):
    confirmed, classification = load("case02_deduction")
    (fee,) = confirmed.money_items
    refundable = confirmed.model_copy(
        update={"money_items": (fee.model_copy(update={"refundable": TriState.YES}),)}
    )
    calc, _ = run(refundable, classification, kb)
    assert "money_items[m1]" not in {c.ref for c in calc.cost_items}
    (excluded,) = calc.excluded_items
    assert excluded.ref == "money_items[m1]"
    assert excluded.reason_code == "EXCLUDED_REFUNDABLE"
    assert excluded.amount_total == fee.amount * max(len(fee.dates), 1)


def test_counted_item_is_not_listed_as_excluded(kb):
    confirmed, classification = load("case02_deduction")
    calc, _ = run(confirmed, classification, kb)
    assert calc.excluded_items == ()
    assert "money_items[m1]" in {c.ref for c in calc.cost_items}


def test_every_excluded_reason_has_template(kb):
    from app.modules.rule_engine import costs

    source = Path(costs.__file__).read_text(encoding="utf-8")
    import re

    codes = set(re.findall(r'"(EXCLUDED_[A-Z_]+)"', source))
    assert codes
    assert codes <= set(kb.templates.report.cost_reasons)
