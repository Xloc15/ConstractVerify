import json
from pathlib import Path

import pytest

from app.contracts.errors import AppError
from app.contracts.extraction import ExtractionResult
from app.contracts.loan import ConfirmEdits, MoneyItemDecision
from app.modules.classify.service import run as classify
from app.modules.confirm.service import run


def load(name):
    path = Path(__file__).parents[2] / "fixtures/cases" / name / "extraction.json"
    return ExtractionResult.model_validate(json.loads(path.read_text(encoding="utf-8")))


def decision(item):
    return MoneyItemDecision(**{key: getattr(item, key) for key in MoneyItemDecision.model_fields})


def test_deduction_is_derived_and_needs_explicit_confirmation(kb):
    ext = load("case02_deduction")
    classification = classify(ext, "individual", kb)
    edits = ConfirmEdits(
        extraction_id=ext.extraction_id, money_item_decisions=[decision(ext.money_items[0])]
    )
    with pytest.raises(AppError) as error:
        run(ext, classification, edits, None)
    assert error.value.code == "CONFIRM_DERIVED_REQUIRED"
    assert error.value.detail["amount_received"] == 8_000_000
    edits.confirmed_derived = ["fields.amount_received"]
    result = run(ext, classification, edits, None)
    assert result.amount_received.source == "derived"
    assert result.amount_received.value == 8_000_000
    assert result.money_items[0].deducted_from_disbursement
    assert result.repayment_schedule.items[0].amount == 10_300_000
    assert not hasattr(result.money_items[0], "counts_as_cost")


def test_daily_schedule_needs_confirmation(kb):
    ext = load("case03_daily")
    edits = ConfirmEdits(extraction_id=ext.extraction_id)
    classification = classify(ext, "individual", kb)
    with pytest.raises(AppError, match="CONFIRM_DERIVED_REQUIRED"):
        run(ext, classification, edits, None)
    edits.confirmed_derived = ["repayment_schedule"]
    result = run(ext, classification, edits, None)
    assert len(result.repayment_schedule.items) == 100
    assert str(result.repayment_schedule.items[-1].due) == "2026-04-11"
    assert sum(item.amount for item in result.repayment_schedule.items) == 11_000_000


def test_percentage_fee_computed_by_code(kb):
    from decimal import Decimal

    ext = load("case02_deduction")
    item = ext.money_items[0]
    item.amount_kind, item.amount, item.percent, item.percent_base = (
        "percent_of_base",
        None,
        Decimal("0.20"),
        "principal_stated",
    )
    edits = ConfirmEdits(extraction_id=ext.extraction_id, money_item_decisions=[decision(item)])
    with pytest.raises(AppError) as exc:
        run(ext, classify(ext, "individual", kb), edits, None)
    assert exc.value.detail["money_amounts"]["m1"] == 2_000_000
    edits.confirmed_derived = exc.value.detail["fields"]
    result = run(ext, classify(ext, "individual", kb), edits, None)
    assert result.amount_received.value == 8_000_000


def test_missing_fee_base_blocks_calculation(kb):
    from decimal import Decimal

    ext = load("case02_deduction")
    item = ext.money_items[0]
    item.amount_kind, item.amount, item.percent, item.percent_base = (
        "percent_of_base",
        None,
        Decimal("0.20"),
        "outstanding",
    )
    edits = ConfirmEdits(extraction_id=ext.extraction_id, money_item_decisions=[decision(item)])
    result = run(ext, classify(ext, "individual", kb), edits, None)
    assert result.amount_received.value is None
    assert any(u.field == "money_items[m1]" and u.blocks_calculation for u in result.unresolved)
