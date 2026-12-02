import json

import pytest
from pydantic import ValidationError

from app.contracts.common import Evidence, FieldValue, canonical_hash
from app.contracts.document_structure import SourceFact
from app.contracts.extraction import UnaccountedAmount
from app.contracts.loan import ConfirmEdits, ConfirmedLoanInfo
from app.modules.classify.service import run as classify
from app.modules.confirm import provenance
from app.modules.confirm.service import run


def confirm(extracted, kb, previous=None, **kwargs):
    edits = ConfirmEdits(
        extraction_id=extracted.extraction_id,
        based_on_version=previous.version if previous else None,
        **kwargs,
    )
    return run(extracted, classify(extracted, "individual", kb), edits, previous)


def test_xai_does_not_change_business_hash_or_calculation(extracted, kb):
    from app.modules.rule_engine.service import run as calculate

    result = confirm(extracted, kb)
    assert result.hash == canonical_hash(
        result.model_dump(mode="json", exclude={"intake_explanation"}), exclude={"hash", "version"}
    )
    trace = result.intake_explanation
    assert (trace.confirmed_hash, trace.confirmed_version) == (result.hash, 1)
    assert trace.extraction_id == extracted.extraction_id
    classification = classify(extracted, "individual", kb)
    assert calculate(result, classification, kb) == calculate(
        result.model_copy(update={"intake_explanation": None}), classification, kb
    )
    ConfirmedLoanInfo.model_validate_json(result.model_dump_json())


def test_edit_is_not_presented_as_original_evidence(extracted, kb):
    first = confirm(extracted, kb)
    second = confirm(
        extracted,
        kb,
        first,
        field_overrides={"fields.amount_received": 9_000_000},
        acknowledged_warnings=["RECEIVED_GAP_UNEXPLAINED"],
    )
    trace = next(f for f in second.intake_explanation.fields if f.path == "fields.amount_received")
    assert trace.source == "user_edited" and trace.changed_from_extraction
    assert json.loads(trace.original_value_json) == 10_000_000
    assert json.loads(trace.current_value_json) == 9_000_000
    assert "USER_VALUE_NOT_SOURCE_QUOTE" in trace.reason_codes
    assert trace.sources[0].evidence == extracted.fields.amount_received.evidence
    assert any(c.path == trace.path and c.version == 2 for c in second.intake_explanation.changes)
    assert first.intake_explanation.confirmed_version == 1


def test_reopen_and_identical_override_preserve_source(extracted, kb):
    first = confirm(extracted, kb)
    second = confirm(extracted, kb, first, field_overrides={"fields.amount_received": 10_000_000})
    assert second.amount_received.source == first.amount_received.source == "extracted"
    assert first.hash == second.hash
    assert first.intake_explanation.changes == second.intake_explanation.changes


def test_preview_is_read_only_and_bound_to_current_edits(extracted, kb):
    first = confirm(extracted, kb)
    before = first.model_dump_json()
    edits = ConfirmEdits(
        extraction_id=extracted.extraction_id,
        based_on_version=1,
        field_overrides={"fields.amount_received": 9_000_000},
    )
    view = run(extracted, classify(extracted, "individual", kb), edits, first, preview=True)
    field = next(f for f in view.fields if f.path == "fields.amount_received")
    assert field.value == 9_000_000
    assert json.loads(field.explanation.current_value_json) == field.value
    assert first.model_dump_json() == before
    assert view.scope_explanations


def test_bad_location_is_not_marked_as_verified(extracted):
    extracted.fields.principal_stated.evidence = Evidence(page=99, clause_id="missing", quote="x")
    trace = provenance.field_explanation(extracted, "principal_stated", 10_000_000, "extracted")
    assert not trace.sources[0].location_checked
    assert trace.sources[0].context_only
    assert "SOURCE_LOCATION_UNVERIFIED" in trace.reason_codes


def test_multiple_context_sources_do_not_claim_component_validation(extracted):
    field = extracted.fields.interest
    loc = extracted.fields.repayment.evidence
    extracted.source_facts.append(SourceFact(field="interest", evidence=loc))
    trace = provenance.field_explanation(extracted, "interest", field.value, "extracted")
    assert len(trace.sources) == 2
    assert all(s.context_only for s in trace.sources)
    assert trace.component_paths


def test_missing_value_is_not_zero(extracted, kb):
    extracted.fields.amount_received = FieldValue(
        value=None, status="not_stated", raw_text=None, confidence=None, evidence=None
    )
    result = confirm(extracted, kb)
    trace = next(f for f in result.intake_explanation.fields if f.path == "fields.amount_received")
    assert trace.current_value_json == "null"
    assert not trace.sources
    assert "VALUE_UNAVAILABLE" in trace.reason_codes


def test_derived_receipt_records_dependencies(kb):
    from tests.modules.confirm.test_deductions import decision, load

    ext = load("case02_deduction")
    result = confirm(
        ext,
        kb,
        money_item_decisions=[decision(ext.money_items[0])],
        confirmed_derived=["fields.amount_received"],
    )
    trace = next(f for f in result.intake_explanation.fields if f.path == "fields.amount_received")
    assert trace.source == "derived"
    assert "fields.principal_stated" in trace.dependency_paths
    assert json.loads(trace.current_value_json) == 8_000_000


def test_old_confirmation_history_is_not_invented(extracted, kb):
    old = confirm(extracted, kb).model_copy(update={"intake_explanation": None})
    result = confirm(extracted, kb, old)
    assert not result.intake_explanation.history_complete


def test_history_is_bounded(extracted, kb, monkeypatch):
    monkeypatch.setattr(provenance, "HISTORY_LIMIT", 1)
    first = confirm(extracted, kb)
    second = confirm(
        extracted,
        kb,
        first,
        field_overrides={"fields.amount_received": 9_000_000},
        acknowledged_warnings=["RECEIVED_GAP_UNEXPLAINED"],
    )
    third = confirm(
        extracted,
        kb,
        second,
        field_overrides={"fields.amount_received": 8_000_000},
        acknowledged_warnings=["RECEIVED_GAP_UNEXPLAINED"],
    )
    assert len(third.intake_explanation.changes) == 1
    assert third.intake_explanation.history_truncated
    assert third.intake_explanation.changes[0].version == 3


@pytest.mark.parametrize(
    "key,value",
    [
        ("confirmed_hash", "wrong"),
        ("confirmed_version", 999),
        ("extraction_id", "other"),
        ("classification_hash", "other"),
    ],
)
def test_cross_version_explanations_rejected(extracted, kb, key, value):
    data = confirm(extracted, kb).model_dump(mode="json")
    data["intake_explanation"][key] = value
    with pytest.raises(ValidationError, match="different confirmation"):
        ConfirmedLoanInfo.model_validate(data)


def test_repeated_disposition_is_not_a_new_change(extracted, kb):
    extracted.unaccounted_amounts = [
        UnaccountedAmount(
            id="u1",
            raw_text="0 đồng",
            amount=0,
            page=1,
            clause_id=extracted.clauses[0].id,
            context="Phí bằng 0 đồng",
        )
    ]
    decision = {"id": "u1", "action": "ignore", "reason": "Không có khoản thu"}
    first = confirm(extracted, kb, unaccounted_decisions=[decision])
    second = confirm(extracted, kb, first, unaccounted_decisions=[decision])
    assert first.intake_explanation.changes == second.intake_explanation.changes
    assert "Không có khoản thu" not in second.intake_explanation.model_dump_json()
