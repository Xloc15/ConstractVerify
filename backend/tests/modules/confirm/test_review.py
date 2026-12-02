import pytest

from app.contracts.common import FieldValue
from app.contracts.errors import AppError
from app.contracts.loan import ConfirmEdits
from app.modules.classify.service import run as classify
from app.modules.confirm.service import run


def test_review_is_read_only_and_gate_is_enforced(extracted, kb):
    classification = classify(extracted, "individual", kb)
    edits = ConfirmEdits(extraction_id=extracted.extraction_id, review_required=True)
    before = extracted.model_dump_json()
    view = run(extracted, classification, edits, None, preview=True)
    assert view.pending_count == 5
    assert before == extracted.model_dump_json()
    with pytest.raises(AppError, match="CONFIRM_REVIEW_REQUIRED"):
        run(extracted, classification, edits, None)
    edits.confirmed_fields = view.pending
    assert run(extracted, classification, edits, None).version == 1


def test_acknowledged_absence_is_not_invented(extracted, kb):
    extracted.fields.amount_received = FieldValue(
        value=None, status="not_stated", raw_text=None, confidence=None, evidence=None
    )
    classification = classify(extracted, "individual", kb)
    edits = ConfirmEdits(extraction_id=extracted.extraction_id, review_required=True)
    view = run(extracted, classification, edits, None, preview=True)
    edits.confirmed_fields = view.pending
    result = run(extracted, classification, edits, None)
    assert result.amount_received.value is None
    assert any(
        x.field == "fields.amount_received" and x.blocks_calculation for x in result.unresolved
    )


def test_preview_rejects_stale_version(extracted, kb):
    edits = ConfirmEdits(extraction_id=extracted.extraction_id, based_on_version=2)
    with pytest.raises(AppError, match="CONFIRM_VERSION_CONFLICT"):
        run(extracted, classify(extracted, "individual", kb), edits, None, preview=True)
