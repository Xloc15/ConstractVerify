"""Cửa vào duy nhất của module `classify` (người làm: Hưng).

Chữ ký hàm: docs/ConstractVerify_Phan_cong.md §3.2. File nội bộ của module do người làm tự quyết.
"""

import hashlib
import json

from app.contracts.classification import Classification, LenderKind
from app.contracts.extraction import ExtractionResult
from app.platform.knowledge.models import KnowledgeBase


def run(
    extraction: ExtractionResult, user_lender_kind: LenderKind, kb: KnowledgeBase
) -> Classification:
    user = LenderKind(user_lender_kind)
    kind = extraction.document.kind
    document = kind.value or "unclear"
    currency = extraction.document.currency
    signals = {s.code for s in extraction.contract_type_signals}
    lender, scope, conflict, code = user, "needs_verification", False, "SCOPE_UNKNOWN"
    if kind.status == "found" and kind.value == "not_a_loan":
        lender, scope, code = LenderKind.UNKNOWN, "out_of_scope", "NOT_A_LOAN"
    elif "foreign_currency_or_gold" in signals or (
        currency.status == "found" and currency.value != "VND"
    ):
        scope, code = "out_of_scope", "UNSUPPORTED_CURRENCY"
    elif user == LenderKind.CREDIT_INSTITUTION:
        scope, code = "out_of_scope", "CREDIT_INSTITUTION"
    elif signals & {"credit_institution_name", "credit_license"}:
        conflict, code = True, "LENDER_CONFLICT"
    elif any(
        issue.field.startswith("contract_type_signals.")
        or issue.field in {"document.kind", "document.currency", "parties.lender.kind_hint"}
        for issue in extraction.recovery_issues
    ):
        lender, scope, code = LenderKind.UNKNOWN, "needs_verification", "SCOPE_UNKNOWN"
    elif kind.status != "found" or kind.value == "unclear":
        code = "DOCUMENT_UNCLEAR"
    elif user in {LenderKind.INDIVIDUAL, LenderKind.PAWN_SHOP, LenderKind.APP_LENDER}:
        scope, code = "in_scope", "USER_CHOICE"
    elif (
        extraction.parties.lender.kind_hint.status == "found"
        and extraction.parties.lender.kind_hint.value
        in {
            LenderKind.INDIVIDUAL,
            LenderKind.PAWN_SHOP,
            LenderKind.APP_LENDER,
        }
    ):
        lender, code = extraction.parties.lender.kind_hint.value, "LENDER_HINT_ONLY"
    # Fail loudly on a missing display template instead of returning unexplained codes.
    if code not in kb.intake.templates:
        raise ValueError(f"Missing template: {code}")
    digest = hashlib.sha256(
        json.dumps([extraction.extraction_id, user.value], separators=(",", ":")).encode()
    ).hexdigest()
    return Classification(
        document_kind=document,
        lender_kind_user=user,
        lender_kind=lender,
        scope=scope,
        rule_set=None if scope == "out_of_scope" else "civil_loan",
        conflict=conflict,
        reason_codes=(code,),
        reason_explanations=(kb.intake.templates[code],),
        input_hash=f"sha256:{digest}",
    )
