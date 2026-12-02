from types import SimpleNamespace

import pytest

from app.modules.confirm.linking import valid_link
from app.modules.extraction.coverage import find_unaccounted
from app.modules.extraction.postprocess import process
from app.modules.extraction.raw_schema import VisionExtraction
from app.modules.extraction.vn_money import parse_money


@pytest.mark.parametrize(
    "text",
    [
        "Một trăm triệu đồng.",
        "Một trăm triệu đồng",
        "Một trăm triệu đồng chẵn;",
        "  Một trăm triệu đồng.  ",
        "“Một trăm triệu đồng.”",
    ],
)
def test_money_punctuation(text):
    assert parse_money(text) == 100000000


@pytest.mark.parametrize(
    "context,amount,field,value,expected",
    [
        ("Tiền gốc 1000 đồng", 1000, "principal_stated", 1000, True),
        ("Tiền gốc 1000 đồng", 1000, "principal_stated", 2000, False),
        ("Phí bằng 0 đồng", 0, "amount_received", 100000000, False),
        ("Phí bằng 1000 đồng", 1000, "principal_stated", 1000, False),
        ("Phí trả trước hạn bằng 0 đồng", 0, "prepayment", {"fee_amount": 0}, True),
        ("Phí trả trước hạn bằng 0 đồng", 0, "interest", {"total_amount": 0}, False),
        ("Tiền lãi 1000 đồng", 1000, "interest", {"total_amount": 1000}, True),
        ("Trả 1500 đồng", 1500, "repayment", {"schedule": [{"amount": 1500}]}, True),
    ],
)
def test_links(context, amount, field, value, expected):
    item = SimpleNamespace(context=context, amount=amount)
    assert valid_link(item, "fields." + field, value) is expected


def test_zero_prepayment_is_covered(extracted):
    from app.contracts.common import Evidence, FieldValue
    from app.contracts.extraction import PrepaymentTerms

    c = extracted.clauses[0]
    c.text += "\nPhí trả trước hạn bằng 0 đồng."
    extracted.fields.prepayment = FieldValue(
        value=PrepaymentTerms(allowed="yes", fee_kind="none", fee_amount=0),
        status="found",
        raw_text="Phí trả trước hạn bằng 0 đồng.",
        confidence=None,
        evidence=Evidence(page=c.pages[0], clause_id=c.id, quote="Phí trả trước hạn bằng 0 đồng."),
    )
    assert not any(u.amount == 0 for u in find_unaccounted(extracted, ["đồng"]))


def test_unparseable_words_are_not_numeric_mismatch(extracted, kb):
    data = extracted.model_dump(
        exclude={
            "schema_version",
            "extraction_id",
            "meta",
            "missing",
            "inconsistencies",
            "unaccounted_amounts",
            "page_readings",
            "evidence_review_pages",
            "recovery_issues",
            "source_units",
            "source_facts",
        }
    )
    # Use an existing evidence span so this test addresses parsing, not citation validation.
    words = data["fields"]["principal_in_words"]
    words["value"] = "chữ OCR không đọc được"
    raw = VisionExtraction.model_validate(data)
    result = process(raw, kb.intake, "test")
    assert not any(i.type == "words_vs_digits" for i in result.inconsistencies)
    assert any("money_words_unreadable" in i.issue_codes for i in result.recovery_issues)


def test_wrong_fee_link_is_blocked_by_confirmation_api_logic(extracted, kb):
    from app.contracts.errors import AppError
    from app.contracts.extraction import UnaccountedAmount
    from app.contracts.loan import ConfirmEdits
    from app.modules.classify.service import run as classify
    from app.modules.confirm.service import run

    extracted.unaccounted_amounts = [
        UnaccountedAmount(
            id="u1",
            raw_text="0 đồng",
            amount=0,
            page=1,
            clause_id=extracted.clauses[0].id,
            context="Phí dịch vụ bằng 0 đồng.",
        )
    ]
    edits = ConfirmEdits(
        extraction_id=extracted.extraction_id,
        unaccounted_decisions=[
            {
                "id": "u1",
                "action": "part_of_field",
                "field": "fields.amount_received",
            }
        ],
    )
    with pytest.raises(AppError, match="CONFIRM_FIELD_INVALID"):
        run(extracted, classify(extracted, "individual", kb), edits, None)
    view = run(extracted, classify(extracted, "individual", kb), edits, None, preview=True)
    assert "unaccounted_amounts[u1]" in view.pending


def test_rate_kept_but_unsupported_total_removed(extracted, kb):
    from app.contracts.common import Evidence, FieldValue
    from app.contracts.extraction import InterestTerms
    from app.modules.extraction.semantic_safety import apply

    clause = extracted.clauses[0]
    clause.text += "\nLãi suất 12%/năm."
    extracted.fields.interest = FieldValue(
        value=InterestTerms(
            kind="rate",
            rate="0.12",
            period="year",
            total_amount=12000000,
            method="on_initial",
            base="principal_stated",
        ),
        status="found",
        confidence=None,
        raw_text="Lãi suất 12%/năm.",
        evidence=Evidence(page=clause.pages[0], clause_id=clause.id, quote="Lãi suất 12%/năm."),
    )
    apply(extracted)
    assert str(extracted.fields.interest.value.rate) == "0.12"
    assert extracted.fields.interest.value.total_amount is None
    assert any(
        "unsupported_optional_interest_amount" in x.issue_codes for x in extracted.recovery_issues
    )
