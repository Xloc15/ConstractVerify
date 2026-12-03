from datetime import date
from types import SimpleNamespace

import pytest

from app.contracts.errors import AppError
from app.contracts.extraction import Repayment
from app.contracts.loan import ConfirmEdits
from app.modules.classify.service import run as classify
from app.modules.confirm.linking import valid_link
from app.modules.confirm.schedule import expand
from app.modules.confirm.service import run


def test_rule_link_uses_schema_amount():
    assert valid_link(
        SimpleNamespace(amount=100, context="Mỗi kỳ trả 100 đồng"),
        "fields.repayment",
        {"rule": {"amount_per_installment": 100}},
    )


def test_review_keeps_fields_and_reports_invalid_override(extracted, kb):
    edits = ConfirmEdits(
        extraction_id=extracted.extraction_id,
        field_overrides={"fields.term": {"count": None, "unit": "month"}},
    )
    view = run(extracted, classify(extracted, "individual", kb), edits, None, preview=True)
    assert len(view.fields) == 5
    assert any(i.get("field") == "fields.term" for i in view.issues)


def test_review_reports_bad_schedule_before_core_confirmed(extracted, kb):
    edits = ConfirmEdits(
        extraction_id=extracted.extraction_id,
        field_overrides={
            "fields.repayment": {
                "schedule": [
                    {"due": "2027-01-01", "amount": 115, "principal_part": 100, "interest_part": 12}
                ]
            }
        },
    )
    view = run(extracted, classify(extracted, "individual", kb), edits, None, preview=True)
    assert any(i.get("code") == "CONFIRM_SCHEDULE_INVALID" for i in view.issues)


def test_schedule_rejects_wrong_parts():
    with pytest.raises(AppError, match="CONFIRM_SCHEDULE_INVALID"):
        expand(
            Repayment(
                schedule=[
                    {
                        "due": date(2027, 1, 1),
                        "amount": 115,
                        "principal_part": 100,
                        "interest_part": 12,
                    }
                ]
            ),
            None,
        )


def test_current_words_mismatch_is_reported(extracted, kb):
    edits = ConfirmEdits(
        extraction_id=extracted.extraction_id,
        field_overrides={"fields.principal_in_words": "một triệu đồng"},
    )
    view = run(extracted, classify(extracted, "individual", kb), edits, None, preview=True)
    assert any(i.get("field") == "fields.principal_in_words" for i in view.issues)


@pytest.mark.parametrize("principal", [5_000_000, 100_000_000, 250_000_000])
def test_repeated_principal_can_link_without_adding_a_charge(principal):
    occurrence = SimpleNamespace(amount=principal, context=f"Lãi đơn trên gốc {principal} đồng.")
    assert valid_link(occurrence, "fields.principal_stated", principal)
    assert not valid_link(occurrence, "fields.principal_stated", principal + 1)
    assert not valid_link(occurrence, "fields.interest", {"amount": 12_000_000})


@pytest.mark.parametrize(
    "context", ["Phí hồ sơ bằng 0 đồng", "Bảo hiểm 100 đồng", "Tiền cọc 100 đồng"]
)
def test_fee_cannot_be_hidden_in_equal_principal(context):
    amount = 0 if "0 đồng" in context and "100" not in context else 100
    assert not valid_link(
        SimpleNamespace(amount=amount, context=context), "fields.principal_stated", amount
    )


def test_unaccounted_errors_are_targeted_and_not_duplicated(extracted, kb):
    from app.contracts.extraction import UnaccountedAmount

    extracted.unaccounted_amounts = [
        UnaccountedAmount(
            id="u_zero",
            amount=0,
            raw_text="0 đồng",
            context="Phí hồ sơ bằng 0 đồng",
            page=1,
            clause_id="c1",
        )
    ]
    edits = ConfirmEdits(
        extraction_id=extracted.extraction_id,
        unaccounted_decisions=[
            {"id": "u_zero", "action": "part_of_field", "field": "fields.amount_received"}
        ],
    )
    classification = classify(extracted, "individual", kb)
    view = run(extracted, classification, edits, None, preview=True)
    issues = [i for i in view.issues if i.get("field") == "unaccounted_amounts[u_zero]"]
    assert len(issues) == 1
    assert "u_zero" in issues[0]["message"]
    assert "fields.amount_received" not in issues[0]["candidate_fields"]
    assert all(i.get("field") for i in view.issues)
    edits.unaccounted_decisions[0].action = "ignore"
    edits.unaccounted_decisions[0].field = None
    edits.unaccounted_decisions[0].reason = ""
    view = run(extracted, classification, edits, None, preview=True)
    assert len([i for i in view.issues if i.get("field") == "unaccounted_amounts[u_zero]"]) == 1
    edits.unaccounted_decisions[0].reason = "Nguồn ghi phí bằng 0, không phát sinh khoản thu."
    view = run(extracted, classification, edits, None, preview=True)
    assert "unaccounted_amounts[u_zero]" not in view.pending


def test_link_reads_keywords_only_from_the_semicolon_clause_of_the_amount():
    # Ngữ cảnh hiển thị là cả câu; từ "phí" ở vế khác không biến tiền gốc thành phí.
    context = "Số tiền vay 100.000.000 đồng; lãi suất 12%/năm; phí trả nợ trước hạn 1.000.000 đồng."
    principal = SimpleNamespace(amount=100_000_000, raw_text="100.000.000 đồng", context=context)
    fee = SimpleNamespace(amount=1_000_000, raw_text="1.000.000 đồng", context=context)
    assert valid_link(principal, "fields.principal_stated", 100_000_000)
    assert not valid_link(fee, "fields.principal_stated", 1_000_000)
    assert not valid_link(fee, "fields.interest", {"amount": 1_000_000})
