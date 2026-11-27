from datetime import date

import pytest

from app.contracts.common import FieldValue
from app.contracts.errors import AppError
from app.contracts.loan import ConfirmEdits
from app.modules.classify.service import run as classify
from app.modules.confirm.schedule import advance
from app.modules.confirm.service import run


def test_confirm_and_version(extracted, kb):
    classification = classify(extracted, "individual", kb)
    edits = ConfirmEdits(extraction_id=extracted.extraction_id)
    result = run(extracted, classification, edits, None)
    assert result.principal_stated.value == 10_000_000
    assert result.repayment_schedule.items[0].amount == 10_300_000
    assert result.version == 1 and not result.unresolved
    again = run(extracted, classification, edits.model_copy(update={"based_on_version": 1}), result)
    assert again.version == 2 and again.hash == result.hash
    with pytest.raises(AppError, match="CONFIRM_VERSION_CONFLICT"):
        run(extracted, classification, edits, result)


def test_missing_is_not_zero(extracted, kb):
    extracted.fields.amount_received = FieldValue(
        value=None, status="not_stated", raw_text=None, confidence=None, evidence=None
    )
    result = run(
        extracted,
        classify(extracted, "individual", kb),
        ConfirmEdits(extraction_id=extracted.extraction_id),
        None,
    )
    assert result.amount_received.value is None
    assert any(
        x.field == "fields.amount_received" and x.reason == "not_stated" and x.blocks_calculation
        for x in result.unresolved
    )


def test_invalid_received(extracted, kb):
    edits = ConfirmEdits(
        extraction_id=extracted.extraction_id,
        field_overrides={"fields.amount_received": 11_000_000},
    )
    with pytest.raises(AppError, match="CONFIRM_RECEIVED_INVALID"):
        run(extracted, classify(extracted, "individual", kb), edits, None)


def test_end_of_month():
    assert advance(date(2028, 1, 31), "month", 1) == date(2028, 2, 29)
    assert advance(date(2028, 1, 31), "month", 2) == date(2028, 3, 31)
    assert advance(date(2028, 2, 29), "year", 1) == date(2029, 2, 28)


def test_rate_float_rejected(extracted, kb):
    edits = ConfirmEdits(
        extraction_id=extracted.extraction_id,
        field_overrides={"fields.interest": {"kind": "rate", "rate": 0.1, "period": "year"}},
    )
    with pytest.raises(AppError, match="CONFIRM_FIELD_INVALID"):
        run(extracted, classify(extracted, "individual", kb), edits, None)
