import pytest

from app.contracts.common import Evidence, FieldValue
from app.contracts.extraction import Signal
from app.modules.classify.service import run


@pytest.mark.parametrize(
    "lender,scope",
    [
        ("individual", "in_scope"),
        ("pawn_shop", "in_scope"),
        ("app_lender", "in_scope"),
        ("credit_institution", "out_of_scope"),
        ("unknown", "needs_verification"),
    ],
)
def test_user_choice(extracted, kb, lender, scope):
    assert run(extracted, lender, kb).scope == scope


def test_credit_signal_is_conflict(extracted, kb):
    extracted.contract_type_signals = [
        Signal(code="credit_license", evidence=Evidence(page=1, clause_id="c0"))
    ]
    result = run(extracted, "individual", kb)
    assert result.scope == "needs_verification" and result.conflict


def test_business_is_not_credit(extracted, kb):
    extracted.contract_type_signals = [
        Signal(code="business_registration", evidence=Evidence(page=1, clause_id="c0"))
    ]
    assert run(extracted, "pawn_shop", kb).scope == "in_scope"


def test_unknown_document(extracted, kb):
    extracted.document.kind = FieldValue(
        value=None, status="not_stated", raw_text=None, confidence=None, evidence=None
    )
    assert run(extracted, "individual", kb).scope == "needs_verification"
