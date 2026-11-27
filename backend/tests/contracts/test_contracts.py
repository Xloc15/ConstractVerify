"""Test contract: ví dụ JSON trong Data_Contracts phải parse được, ràng buộc phải chặn đúng."""

from decimal import Decimal

import pytest
from pydantic import ValidationError

from app.contracts.calc import CalculationResult
from app.contracts.classification import Classification
from app.contracts.common import ConfirmedValue, FieldValue, Money, Rate
from app.contracts.extraction import ExtractionResult, InterestTerms, MoneyItem
from app.contracts.finding import Finding
from app.contracts.loan import ConfirmedLoanInfo, ConfirmedMoneyItem, UnaccountedDecision
from app.contracts.report import Report

EV = {"page": 1, "clause_id": "c2", "quote": None, "bbox": None}
NOT_STATED = {
    "value": None,
    "status": "not_stated",
    "raw_text": None,
    "confidence": None,
    "evidence": None,
}


def found(value, raw="x"):
    return {"value": value, "status": "found", "raw_text": raw, "confidence": 0.9, "evidence": EV}


# ── Ví dụ trong Data_Contracts ──

CLASSIFICATION_EXAMPLE = {  # §5
    "schema_version": "1.0",
    "document_kind": "loan_contract",
    "lender_kind_user": "pawn_shop",
    "lender_kind": "pawn_shop",
    "scope": "in_scope",
    "rule_set": "civil_loan",
    "conflict": False,
    "reason_codes": ["USER_CHOICE", "PAWN_BUSINESS_SIGNAL_CONSISTENT"],
    "input_hash": "sha256:...",
}

CONFIRMED_EXAMPLE = {  # §7
    "schema_version": "1.0",
    "version": 2,
    "hash": "sha256:...",
    "extraction_id": "ex_7f3a",
    "classification_hash": "sha256:...",
    "lender_kind": {
        "value": "individual",
        "source": "extracted",
        "original_status": "found",
        "confirmed": True,
    },
    "parties_present": {"lender": True, "borrower": True},
    "id_number_present": {"lender": True, "borrower": True},
    "principal_stated": {
        "value": 10000000,
        "source": "extracted",
        "original_status": "found",
        "confirmed": True,
    },
    "amount_received": {
        "value": 8000000,
        "source": "derived",
        "original_status": "not_stated",
        "confirmed": True,
    },
    "disbursement_date": {
        "value": "2026-11-25",
        "source": "user_edited",
        "original_status": "not_stated",
        "confirmed": True,
    },
    "term": {
        "value": {"count": 3, "unit": "month", "end_date": None},
        "source": "extracted",
        "original_status": "found",
        "confirmed": True,
    },
    "stated_interest": {
        "value": {
            "kind": "rate",
            "rate": "0.01",
            "period": "month",
            "method": "on_initial",
            "base": "principal_stated",
        },
        "source": "extracted",
        "original_status": "found",
        "confirmed": True,
    },
    "repayment_schedule": {
        "source": "derived",
        "items": [
            {"due": "2026-12-25", "amount": 100000, "principal_part": 0, "interest_part": 100000},
            {"due": "2027-01-25", "amount": 100000, "principal_part": 0, "interest_part": 100000},
            {
                "due": "2027-02-25",
                "amount": 10100000,
                "principal_part": 10000000,
                "interest_part": 100000,
            },
        ],
    },
    "money_items": [
        {
            "id": "m1",
            "label": "phí hồ sơ",
            "amount": 2000000,
            "dates": ["2026-11-25"],
            "payer": "borrower",
            "payee": "lender",
            "mandatory": "yes",
            "payee_designated_by_lender": None,
            "refundable": "no",
            "deducted_from_disbursement": True,
            "timing": "at_disbursement",
            "source": "extracted",
        }
    ],
    "late_interest": {
        "value": {"kind": "rate", "rate": "0.05", "period": "day", "base": "overdue_amount"},
        "source": "extracted",
        "original_status": "found",
        "confirmed": True,
    },
    "breach_penalty": {
        "value": None,
        "source": "extracted",
        "original_status": "not_stated",
        "confirmed": True,
    },
    "prepayment": {
        "value": None,
        "source": "extracted",
        "original_status": "not_stated",
        "confirmed": True,
    },
    "signature_blocks": {
        "value": {"lender": "present", "borrower": "present"},
        "source": "extracted",
        "original_status": "found",
        "confirmed": True,
    },
    "unresolved": [
        {"field": "fields.prepayment", "reason": "not_stated", "blocks_calculation": False}
    ],
}


def minimal_extraction() -> dict:
    """ExtractionResult đủ trường, dựa trên ví dụ §4 (bản trong tài liệu là bản rút gọn)."""
    return {
        "schema_version": "1.0",
        "extraction_id": "ex_7f3a",
        "meta": {
            "model": "fake",
            "prompt_version": "extract.v1",
            "created_at": "2026-11-27T10:00:00Z",
        },
        "document": {
            "kind": found("loan_contract", "HỢP ĐỒNG VAY TIỀN"),
            "title_text": "HỢP ĐỒNG VAY TIỀN",
            "currency": found("VND", "đồng"),
        },
        "parties": {
            "lender": {
                "name": found("A"),
                "kind_hint": found("individual"),
                "id_number_present": True,
            },
            "borrower": {"name": found("B"), "id_number_present": True},
        },
        "fields": {
            "principal_stated": found(10000000, "10.000.000đ"),
            "principal_in_words": found("mười triệu đồng"),
            "amount_received": NOT_STATED,
            "disbursement_date": NOT_STATED,
            "term": found({"count": 3, "unit": "month", "end_date": None}),
            "interest": found(
                {
                    "kind": "rate",
                    "rate": "0.01",
                    "amount": None,
                    "per_principal": None,
                    "period": "month",
                    "method": "on_initial",
                    "base": "principal_stated",
                    "total_amount": None,
                },
                "lãi 1%/tháng",
            ),
            "repayment": found(
                {"rule": {"frequency": "month", "count": 3, "principal": "at_maturity"}}
            ),
            "late_interest": NOT_STATED,
            "breach_penalty": NOT_STATED,
            "prepayment": NOT_STATED,
            "signature_blocks": found({"lender": "present", "borrower": "present"}),
        },
        "money_items": [
            {
                "id": "m2",
                "label_in_contract": "tiền giữ chỗ",
                "amount_kind": "fixed",
                "amount": 300000,
                "percent": None,
                "percent_base": None,
                "raw_text": "Bên B nộp tiền giữ chỗ 300.000đ mỗi tháng",
                "payer": "borrower",
                "payee": "lender",
                "mandatory": "yes",
                "payee_designated_by_lender": None,
                "timing": "periodic",
                "frequency": "month",
                "occurrences": 3,
                "deducted_from_disbursement": "no",
                "refundable": "unclear",
                "nature": "unknown",
                "nature_reason": "Không rõ có hoàn lại hay không",
                "confidence": 0.6,
                "evidence": {
                    "page": 2,
                    "clause_id": "c5",
                    "quote": "tiền giữ chỗ 300.000đ mỗi tháng",
                    "bbox": None,
                },
            }
        ],
        "clauses": [
            {
                "id": "c3",
                "kind": "article",
                "pages": [1],
                "heading": "Điều 3. Lãi suất và phí",
                "text": "...",
            }
        ],
        "missing": [
            {
                "field": "fields.amount_received",
                "reason": "not_stated",
                "impact_code": "NEEDS_USER_INPUT",
            }
        ],
        "inconsistencies": [
            {
                "type": "stated_vs_received",
                "fields": ["fields.principal_stated", "money_items[m1]"],
                "detail_code": "DEDUCTION_AT_DISBURSEMENT",
            }
        ],
        "unaccounted_amounts": [
            {
                "id": "u1",
                "raw_text": "500.000đ",
                "amount": 500000,
                "page": 2,
                "clause_id": "c7",
                "context": "...chi phí phát sinh 500.000đ...",
            }
        ],
        "contract_type_signals": [
            {
                "code": "pawn_business",
                "evidence": {"page": 1, "clause_id": "c0", "quote": "dịch vụ cầm đồ", "bbox": None},
            }
        ],
    }


def test_examples_parse() -> None:
    Classification.model_validate(CLASSIFICATION_EXAMPLE)
    ConfirmedLoanInfo.model_validate(CONFIRMED_EXAMPLE)
    ExtractionResult.model_validate(minimal_extraction())


def test_extra_field_rejected() -> None:
    with pytest.raises(ValidationError):
        Classification.model_validate({**CLASSIFICATION_EXAMPLE, "la": 1})


# ── §0.1 Kiểu dữ liệu ──


def test_rate_is_string_in_json_and_rejects_float() -> None:
    t = InterestTerms.model_validate(
        {
            "kind": "rate",
            "rate": "0.010",
            "period": "month",
            "method": "on_initial",
            "base": "principal_stated",
        }
    )
    assert t.rate == Decimal("0.01")
    assert '"rate":"0.01"' in t.model_dump_json()
    with pytest.raises(ValidationError):
        InterestTerms.model_validate(
            {
                "kind": "rate",
                "rate": 0.01,
                "period": "month",
                "method": "on_initial",
                "base": "principal_stated",
            }
        )


def test_money_strict_non_negative() -> None:
    from pydantic import TypeAdapter

    ta = TypeAdapter(Money)
    assert ta.validate_python(0) == 0
    for bad in (-1, 1.5, "100", True):
        with pytest.raises(ValidationError):
            ta.validate_python(bad)
    TypeAdapter(Rate).validate_python("1.1406")


# ── §2.2, §2.3 ──


def test_field_value_status_rules() -> None:
    FieldValue[int].model_validate(NOT_STATED)
    with pytest.raises(ValidationError):  # found thiếu evidence
        FieldValue[int].model_validate({**found(1), "evidence": None})
    with pytest.raises(ValidationError):  # not_stated nhưng có value
        FieldValue[int].model_validate({**NOT_STATED, "value": 1})
    with pytest.raises(ValidationError):  # thiếu key
        FieldValue[int].model_validate({"value": None, "status": "not_stated"})


def test_derived_must_be_confirmed() -> None:
    with pytest.raises(ValidationError):
        ConfirmedValue[int].model_validate(
            {"value": 1, "source": "derived", "original_status": "not_stated", "confirmed": False}
        )


# ── Ràng buộc từng object ──


def test_classification_rule_set_vs_scope() -> None:
    with pytest.raises(ValidationError):
        Classification.model_validate({**CLASSIFICATION_EXAMPLE, "scope": "out_of_scope"})


def test_frozen_objects() -> None:
    c = ConfirmedLoanInfo.model_validate(CONFIRMED_EXAMPLE)
    with pytest.raises(ValidationError):
        c.version = 3  # type: ignore[misc]
    with pytest.raises(AttributeError):
        c.money_items.append(None)  # type: ignore[attr-defined]  # tuple, không sửa được


def test_confirmed_hash_ignores_version() -> None:
    a = ConfirmedLoanInfo.model_validate(CONFIRMED_EXAMPLE)
    b = a.model_copy(update={"version": 9, "hash": "khac"})
    assert a.compute_hash() == b.compute_hash()
    assert a.compute_hash().startswith("sha256:")


def test_confirmed_money_item_party_not_unknown() -> None:
    item = {**CONFIRMED_EXAMPLE["money_items"][0], "payee": "unknown"}
    with pytest.raises(ValidationError):
        ConfirmedMoneyItem.model_validate(item)


def test_money_item_payee_designated_only_for_third_party() -> None:
    item = {**minimal_extraction()["money_items"][0], "payee_designated_by_lender": "yes"}
    with pytest.raises(ValidationError):
        MoneyItem.model_validate(item)


def test_unaccounted_decision_action_needs_matching_field() -> None:
    UnaccountedDecision.model_validate({"id": "u1", "action": "ignore"})
    with pytest.raises(ValidationError):
        UnaccountedDecision.model_validate({"id": "u1", "action": "part_of_field"})


def test_duplicate_ids_rejected() -> None:
    data = minimal_extraction()
    data["clauses"] = data["clauses"] * 2
    with pytest.raises(ValidationError):
        ExtractionResult.model_validate(data)


def test_finding_needs_trap_or_rule() -> None:
    base = {
        "id": "fc1",
        "sources": ["clause_analysis"],
        "type": "unfavorable",
        "severity": "medium",
        "action": "ask_lender",
    }
    with pytest.raises(ValidationError):
        Finding.model_validate(base)
    Finding.model_validate({**base, "trap_code": "T11"})


def test_calculation_and_report_minimal() -> None:
    CalculationResult.model_validate(
        {
            "input_hash": "sha256:...",
            "status": "ok",
            "total_paid": 10300000,
            "total_cost": 2300000,
            "legal_rate": {
                "value": "1.1406",
                "formula_id": "simple_on_avg_outstanding_v1",
                "day_count": "actual/365",
            },
            "cap_multiple": "5.7",
            "rate_zone": "criminal_level",
            "cashflows": [
                {
                    "date": "2026-11-25",
                    "amount": -8000000,
                    "kind": "disbursement",
                    "ref": "fields.amount_received",
                }
            ],
        }
    )
    Report.model_validate(
        {
            "input_hash": "sha256:...",
            "verdict": "insufficient",
            "verdict_reason_code": "OUT_OF_SCOPE_CREDIT_INSTITUTION",
            "headline": "...",
            "disclaimer": "...",
            "branch_status": {"rule_engine": "skipped", "clause_analysis": "skipped"},
            "numbers": None,
            "breakdown": None,
        }
    )
