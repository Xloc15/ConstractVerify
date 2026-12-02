"""Intake invariants across wording, labels and source pages. No provider calls."""

import json

import pytest

from app.contracts.extraction import Clause
from app.contracts.prepayment import normalize_prepayment
from app.modules.extraction.adapter import convert
from app.modules.extraction.compact_schema import CompactVision
from app.modules.extraction.postprocess import check_evidence, process
from app.modules.extraction.structure import build


def raw(path, value, quote):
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
                "clause": 1,
                "quote": quote,
                "status": "found",
                "data_state": "extracted",
            }
        ],
    )


@pytest.mark.parametrize(
    "quote",
    ["Phí trả trước hạn bằng 0 đồng.", "Không thu phí.", "Miễn phí.", "Phí trả trước hạn: 0 đồng."],
)
def test_explicit_free_is_retained(quote):
    ex = convert(raw("fields.prepayment", {"allowed": "yes", "fee_kind": "none"}, quote))
    assert ex.fields.prepayment.value.fee_kind == "none"


@pytest.mark.parametrize(
    "kind,key,value,expected",
    [
        ("fixed_amount", "fee_amount", 0, "none"),
        ("rate", "fee_rate", "0.00", "none"),
        ("fixed_amount", "fee_amount", 200000, "fixed_amount"),
        ("rate", "fee_rate", "0.02", "rate"),
    ],
)
def test_zero_and_positive_are_distinct(kind, key, value, expected):
    assert (
        normalize_prepayment({"allowed": "yes", "fee_kind": kind, key: value})["fee_kind"]
        == expected
    )


def test_mention_of_prepayment_is_not_proof_of_no_fee():
    assert (
        normalize_prepayment({"allowed": "yes", "fee_kind": "none"}, "Được trả nợ trước hạn.")[
            "fee_kind"
        ]
        == "unknown"
    )


def test_agreed_rate_next_to_legal_guidance_survives():
    q = "Lãi suất vay: 13%/năm. Theo chú thích pháp luật, không được vượt quá 20%/năm."
    ex = convert(
        raw(
            "fields.interest",
            {
                "kind": "rate",
                "rate": "0.13",
                "period": "year",
                "method": "on_initial",
                "base": "principal_stated",
            },
            q,
        )
    )
    assert str(ex.fields.interest.value.rate) == "0.13"


def test_legal_ceiling_alone_never_becomes_agreed_interest():
    ex = convert(
        raw(
            "fields.interest",
            {
                "kind": "rate",
                "rate": "0.2",
                "period": "year",
                "method": "unknown",
                "base": "unknown",
            },
            "Lãi suất không được vượt quá 20%/năm.",
        )
    )
    assert ex.fields.interest.value is None


@pytest.mark.parametrize("a,b", [("A", "B"), ("X", "Y")])
def test_party_continuation_and_provisions(a, b):
    clauses = [
        Clause(
            id="c1",
            kind="article",
            pages=[1],
            text=(
                f"BÊN {a}. BÊN CHO VAY: ÔNG/BÀ ...\nSinh ngày: ....\n"
                f"BÊN {b}. BÊN VAY TIỀN: ÔNG/BÀ ..."
            ),
        ),
        Clause(
            id="c2",
            kind="article",
            pages=[2],
            text="Hộ khẩu thường trú: ....\nĐiều 12. Trả nợ\n12.1. Hoàn trả theo Khoản 11.2.",
        ),
    ]
    units, _ = build(clauses)
    assert units[1].owner == "lender" and units[1].party_label == a
    assert units[3].owner == "borrower" and units[3].party_label == b
    assert units[-1].owner is None and units[-1].references == ["11.2"]
    for u in units:
        c = next(c for c in clauses if c.id == u.evidence.clause_id)
        assert u.evidence.quote in c.text and u.evidence.page in c.pages


def test_options_and_partial_facts_are_not_invented_cashflows():
    c = Clause(
        id="c1",
        kind="article",
        pages=[1],
        text=(
            "[Đã chọn: cá nhân]\nNhánh tổ chức: không áp dụng.\n"
            "Thời hạn vay: .... (một) năm kể từ ngày ...\nChuyển giao thành .... đợt"
        ),
    )
    units, facts = build([c])
    assert [u.selection for u in units[:2]] == ["selected", "not_applicable"]
    assert {f.field for f in facts} == {"term", "disbursement_plan"}
    assert "(một) năm" in facts[0].evidence.quote


@pytest.mark.parametrize(
    "labels,conflict", [("A A", True), ("A B", False), ("X X", True), ("X Y", False)]
)
def test_signature_label_conflict_keeps_source(kb, labels, conflict):
    a, b = labels.split()
    quote = f"ĐẠI DIỆN BÊN {a}\nĐẠI DIỆN BÊN {b}"
    result = process(
        convert(
            raw("fields.signature_blocks", {"lender": "present", "borrower": "present"}, quote)
        ),
        kb.intake,
        "test",
    )
    assert (result.fields.signature_blocks.value is None) == conflict
    assert result.fields.signature_blocks.evidence.quote == quote
    assert bool(result.recovery_issues) == conflict
    check_evidence(result)


def test_repayment_words_retained_without_making_schedule(kb):
    quote = "Trả lại đầy đủ tiền vay cho bên cho vay theo ngày đến hạn thanh toán."
    r = raw("fields.term", None, quote)
    r.fields = []
    result = process(convert(r), kb.intake, "test")
    assert result.fields.repayment.status == "ambiguous"
    assert result.fields.repayment.value is None
    assert quote in result.fields.repayment.evidence.quote


@pytest.mark.parametrize("text", ["Không giải ngân nhiều đợt.", "Thời hạn vay: 365 ngày."])
def test_complete_or_negated_terms_are_not_missing(text):
    _, facts = build([Clause(id="c1", kind="article", pages=[1], text=text)])
    assert not facts


@pytest.mark.parametrize(
    "kind,extra", [("fixed_amount", {"fee_amount": 0}), ("rate", {"fee_rate": "0"})]
)
def test_user_zero_fee_cannot_trigger_positive_fee_rule(extracted, kb, kind, extra):
    from app.contracts.loan import ConfirmEdits
    from app.modules.classify.service import run as classify
    from app.modules.confirm.service import run as confirm
    from app.modules.rule_engine.service import run as calculate

    classification = classify(extracted, "individual", kb)
    edits = ConfirmEdits(
        extraction_id=extracted.extraction_id,
        field_overrides={"fields.prepayment": {"allowed": "yes", "fee_kind": kind, **extra}},
    )
    confirmed = confirm(extracted, classification, edits, None)
    assert confirmed.prepayment.value.fee_kind == "none"
    _, findings = calculate(confirmed, classification, kb)
    assert not any(
        f.rule_id == "R-PREPAYMENT" and f.params.get("variant") == "fee" for f in findings
    )


@pytest.mark.parametrize(
    "text,blocked",
    [
        ("Chuyển giao thành 01 đợt", False),
        ("Chuyển giao thành 03 đợt", True),
        ("Chuyển giao thành .... đợt", True),
    ],
)
def test_unrepresentable_disbursement_is_blocked(extracted, kb, text, blocked):
    from app.contracts.document_structure import SourceFact
    from app.contracts.loan import ConfirmEdits
    from app.modules.classify.service import run as classify
    from app.modules.confirm.service import run as confirm
    from app.modules.rule_engine.service import run as calculate

    extracted.source_facts = [
        SourceFact(
            field="disbursement_plan", evidence={"page": 1, "clause_id": "c1", "quote": text}
        )
    ]
    classification = classify(extracted, "individual", kb)
    confirmed = confirm(
        extracted, classification, ConfirmEdits(extraction_id=extracted.extraction_id), None
    )
    calc, _ = calculate(confirmed, classification, kb)
    assert (calc.status == "insufficient_data") == blocked
