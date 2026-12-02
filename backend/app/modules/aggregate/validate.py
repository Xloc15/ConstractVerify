"""Kiểm chứng tất định từng finding (Kien_truc §2 mục 5, Data_Contracts §9.3)."""

import re
import unicodedata

from app.contracts.classification import Classification
from app.contracts.enums import FindingSource, FindingType, Scope, ValidationErrorCode
from app.contracts.extraction import ExtractionResult
from app.contracts.finding import Finding, TraceStep
from app.platform.knowledge.models import KnowledgeBase

RANK = {
    FindingType.INSUFFICIENT_BASIS: 0,
    FindingType.UNFAVORABLE: 1,
    FindingType.LEGAL_RISK: 2,
    FindingType.FRAUD_SIGNAL: 3,
}
_SPACE = re.compile(r"\s+")


def norm(text: str) -> str:
    return _SPACE.sub(" ", unicodedata.normalize("NFC", text)).strip()


def _negation_cut(clause_text: str, quote: str, negations: list[str]) -> bool:
    """Đoạn trích có cắt mất từ phủ định đứng ngay trước nó không ("không được" → "được")."""
    start = clause_text.find(quote)
    before = re.split(r"[.;!?]", clause_text[:start])[-1].split()
    words = {w.casefold().strip(",.;:()\"'") for w in before}
    return bool(words & {n.casefold() for n in negations})


def errors_for(
    finding: Finding,
    classification: Classification,
    extraction: ExtractionResult | None,
    kb: KnowledgeBase,
) -> list[ValidationErrorCode]:
    errors: list[ValidationErrorCode] = []
    if finding.trap_code is not None:
        trap = kb.traps.get(finding.trap_code)
        if trap is None:
            errors.append(ValidationErrorCode.TRAP_NOT_FOUND)
        else:
            if classification.lender_kind not in trap.applies_to:
                errors.append(ValidationErrorCode.TRAP_NOT_APPLICABLE)
            if RANK[finding.type] > RANK[trap.max_type]:
                errors.append(ValidationErrorCode.TRAP_MAX_TYPE_EXCEEDED)

    clauses = {c.id: c for c in extraction.clauses} if extraction else {}
    for loc in finding.locations:
        clause = clauses.get(loc.clause_id)
        if clause is None:
            errors.append(ValidationErrorCode.CLAUSE_NOT_FOUND)
            continue
        if loc.page not in clause.pages:
            errors.append(ValidationErrorCode.CLAUSE_NOT_FOUND)
        if loc.quote is None:
            if FindingSource.CLAUSE_ANALYSIS in finding.sources:
                errors.append(ValidationErrorCode.QUOTE_NOT_SUBSTRING)
            continue
        text, quote = norm(clause.text), norm(loc.quote)
        if not quote or quote not in text:
            errors.append(ValidationErrorCode.QUOTE_NOT_SUBSTRING)
        elif _negation_cut(text, quote, kb.guard.negation_words):
            errors.append(ValidationErrorCode.NEGATION_CHANGED)

    if any(c not in kb.chunks for c in finding.legal_basis):
        errors.append(ValidationErrorCode.CHUNK_NOT_FOUND)

    if finding.type is FindingType.LEGAL_RISK:
        rule = None
        if finding.rule_id and classification.rule_set:
            try:
                rule = kb.rule_set(classification.rule_set.value).rule(finding.rule_id)
            except KeyError:
                rule = None
        if rule is None or not rule.verified:
            errors.append(ValidationErrorCode.RULE_NOT_VERIFIED)
        if classification.scope is not Scope.IN_SCOPE:
            errors.append(ValidationErrorCode.SCOPE_NEEDS_VERIFICATION)

    # Bằng chứng do LLM #2 đưa ra phải có ít nhất một vị trí.
    if FindingSource.CLAUSE_ANALYSIS in finding.sources and not finding.locations:
        errors.append(ValidationErrorCode.CLAUSE_NOT_FOUND)
    return list(dict.fromkeys(errors))


def downgrade(finding: Finding, errors: list[ValidationErrorCode]) -> Finding:
    """Không qua kiểm chứng → hạ xuống insufficient_basis, giữ original_type. KHÔNG xóa."""
    if not errors:
        return finding
    new_errors = [e for e in dict.fromkeys(errors) if e not in finding.validation_errors]
    step = TraceStep(
        code="DOWNGRADED",
        params={
            "from": finding.type.value,
            "to": FindingType.INSUFFICIENT_BASIS.value,
            "errors": ",".join(e.value for e in new_errors),
        },
    )
    trace = finding.trace + [step] if new_errors else finding.trace
    if finding.type is FindingType.INSUFFICIENT_BASIS:
        return finding.model_copy(
            update={
                "validation_errors": list(dict.fromkeys(finding.validation_errors + errors)),
                "trace": trace,
            }
        )
    return finding.model_copy(
        update={
            "original_type": finding.type,
            "type": FindingType.INSUFFICIENT_BASIS,
            "validation_errors": list(dict.fromkeys(finding.validation_errors + errors)),
            "trace": trace,
        }
    )
