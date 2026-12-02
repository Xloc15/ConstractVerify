import json

import pytest
from pydantic import ValidationError

from app.contracts.common import FieldValue
from app.modules.extraction.adapter import convert
from app.modules.extraction.compact_schema import CompactVision
from app.modules.extraction.postprocess import process


def compact(quote, value, state="blank", path="fields.interest"):
    return CompactVision(
        title_text=None,
        lender_id_number_present=False,
        borrower_id_number_present=False,
        money_items=[],
        signals=[],
        clauses=[{"page": 1, "kind": "article", "text": quote}],
        fields=[
            {
                "path": path,
                "value_json": json.dumps(value),
                "status": "ambiguous" if value is None else "found",
                "data_state": state,
                "clause": 1,
                "quote": quote,
            }
        ],
    )


def test_placeholder_and_partial_rules_retain_source_not_zero(kb):
    raw = compact("Lãi suất: [...] %/năm", None)
    result = process(convert(raw), kb.intake, "mock")
    assert result.fields.interest.value is None
    assert result.fields.interest.data_state == "blank"
    assert result.fields.interest.evidence.quote == raw.fields[0].quote
    assert result.fields.amount_received.data_state == "not_found"
    partial = process(
        convert(compact("Hoàn trả tài sản khi đến hạn.", None, "partial", "fields.repayment")),
        kb.intake,
        "mock",
    )
    assert partial.fields.repayment.value is None
    assert partial.fields.repayment.raw_text == "Hoàn trả tài sản khi đến hạn."


@pytest.mark.parametrize("ceiling", ["20", "32"])
def test_legal_footnote_is_not_agreed_interest(kb, ceiling):
    value = {
        "kind": "rate",
        "rate": str(int(ceiling) / 100),
        "period": "year",
        "method": "on_initial",
        "base": "principal_stated",
    }
    raw = compact(
        f"Lãi suất: [...] %/năm. Lãi suất theo thỏa thuận không được vượt quá {ceiling}%/năm.",
        value,
        "extracted",
    )
    result = process(convert(raw), kb.intake, "mock")
    assert result.fields.interest.value is None
    assert result.fields.interest.data_state == "blank"


@pytest.mark.parametrize("state", ["blank", "not_applicable", "conflicting", "unreadable"])
def test_unknown_is_not_a_numeric_value(state):
    with pytest.raises(ValidationError):
        FieldValue[int](
            value=0,
            status="ambiguous",
            data_state=state,
            raw_text="[...]",
            confidence=None,
            evidence={"page": 1, "clause_id": "c1", "quote": "[...]"},
        )


def test_filled_interest_still_parses(kb):
    raw = compact(
        "Lãi suất: 12%/năm.",
        {
            "kind": "rate",
            "rate": "0.12",
            "period": "year",
            "method": "on_initial",
            "base": "principal_stated",
        },
        "extracted",
    )
    result = process(convert(raw), kb.intake, "mock")
    assert str(result.fields.interest.value.rate) == "0.12"


def test_line_reference_uses_source_and_preserves_continuation(kb):
    raw = compact(
        "Hoàn trả tài sản khi đến hạn\nvà trả lãi theo thỏa thuận.",
        None,
        "partial",
        "fields.repayment",
    )
    raw.fields[0].quote = "model copied incorrectly"
    raw.fields[0].line_start = 1
    raw.fields[0].line_end = 1
    result = process(convert(raw), kb.intake, "mock")
    assert result.fields.repayment.raw_text == raw.clauses[0].text
    raw.fields[0].line_end = 100
    with pytest.raises(ValueError):
        convert(raw)


def test_signature_date_and_asset_value_are_not_receipt(kb):
    result = process(
        convert(compact("Ký ngày [...] tháng [...]", None, "blank", "fields.disbursement_date")),
        kb.intake,
        "mock",
    )
    assert result.fields.disbursement_date.data_state == "not_found"
    result = process(
        convert(compact("Giá trị tài sản: [...]", None, "blank", "fields.amount_received")),
        kb.intake,
        "mock",
    )
    assert result.fields.amount_received.data_state == "not_found"


def test_missing_prepayment_fee_is_unknown_and_notice_is_retained(kb):
    value = {"allowed": "yes", "fee_kind": "none", "notice_days": None}
    raw = compact(
        "Bên vay trả trước hạn phải thông báo trước 05 ngày. Trả lãi đến thời điểm trả.",
        value,
        "extracted",
        "fields.prepayment",
    )
    result = process(convert(raw), kb.intake, "mock")
    assert result.fields.prepayment.value.fee_kind == "unknown"
    assert result.fields.prepayment.value.notice_days == 5
    assert result.fields.prepayment.data_state == "partial"


def test_return_at_maturity_without_amount_is_partial_not_blank(kb):
    result = process(
        convert(compact("Hoàn trả tài sản khi đến hạn.", None, "blank", "fields.repayment")),
        kb.intake,
        "mock",
    )
    assert result.fields.repayment.data_state == "partial"
    assert result.fields.repayment.value is None


def test_model_omission_keeps_relative_repayment_without_fabricating_schedule(kb):
    raw = compact(
        "Hoàn trả tài sản khi đến hạn.\nNếu trả trước hạn phải thông báo trước 07 ngày.", None
    )
    raw.fields = []
    result = process(convert(raw), kb.intake, "mock")
    for name in ("repayment", "prepayment"):
        field = getattr(result.fields, name)
        assert field.data_state == "partial"
        assert field.value is None
        assert field.evidence.quote in result.clauses[0].text
    assert "07 ngày" in result.fields.prepayment.raw_text


def test_context_fallback_does_not_claim_terms_from_irrelevant_text(kb):
    raw = compact("Thời hạn khắc phục vi phạm là [...] ngày.", None)
    raw.fields = []
    result = process(convert(raw), kb.intake, "mock")
    assert result.fields.repayment.data_state == "not_found"
    assert result.fields.prepayment.data_state == "not_found"
