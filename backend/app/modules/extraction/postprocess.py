from datetime import UTC, datetime
from uuid import uuid4

from app.contracts.extraction import (
    ExtractionRecovery,
    ExtractionResult,
    Inconsistency,
    MissingItem,
)
from app.contracts.intake import IntakeKnowledge

from .context import retain_repayment_context
from .coverage import find_unaccounted
from .diagnostics import ExtractionIssue
from .pii import redact
from .raw_schema import VisionExtraction
from .vn_money import parse_money


def check_evidence(result: ExtractionResult) -> None:
    """Evidence phải trỏ tới clause/trang có thật, `quote` là chuỗi con của `clause.text`.

    Kiểm sau khi che PII: quote và clause.text đã được che cùng một cách. Contract không kiểm
    phần này (aggregate kiểm lại cho finding); ở đây ValueError để `service` cho LLM thử lại.
    """
    clauses = {c.id: c for c in result.clauses}

    def walk(value, path="$"):
        if isinstance(value, dict):
            if "clause_id" in value and "quote" in value and "page" in value:
                clause = clauses.get(value["clause_id"])
                if clause is None or value["page"] not in clause.pages:
                    raise ExtractionIssue("clause_reference", path)
                if value["quote"] is not None and value["quote"] not in clause.text:
                    raise ExtractionIssue("quote_not_substring", path)
            for key, item in value.items():
                walk(item, f"{path}.{key}")
        elif isinstance(value, list):
            for index, item in enumerate(value):
                walk(item, f"{path}.{index}")

    walk(result.model_dump(mode="json", exclude={"clauses"}))


def process(
    raw: VisionExtraction,
    knowledge: IntakeKnowledge,
    model: str,
    *,
    prompt_version: str = "extract.v1",
) -> ExtractionResult:
    data = redact(raw.model_dump(mode="json"), knowledge.pii_patterns)
    result = ExtractionResult(
        **data,
        extraction_id=f"ex_{uuid4().hex}",
        meta={"model": model, "prompt_version": prompt_version, "created_at": datetime.now(UTC)},
    )
    from .semantic_safety import apply

    apply(result)
    retain_repayment_context(result)
    check_evidence(result)
    for field in list(result.fields.__dict__.values()) + [
        result.document.kind,
        result.document.currency,
        result.parties.lender.name,
        result.parties.lender.kind_hint,
        result.parties.borrower.name,
    ]:
        if field.data_state is None:
            field.data_state = {
                "found": "extracted",
                "not_stated": "not_found",
                "unreadable": "unreadable",
                "ambiguous": "partial",
            }[field.status]
    for name in knowledge.required_for_calculation + knowledge.review_fields:
        field = getattr(result.fields, name)
        if field.status != "found":
            result.missing.append(
                MissingItem(
                    field=f"fields.{name}",
                    reason=field.status,
                    impact_code="NEEDS_USER_INPUT"
                    if name in knowledge.required_for_calculation
                    else "REVIEW_FIELD",
                )
            )
    principal = result.fields.principal_stated.value
    words = result.fields.principal_in_words.value
    if principal is not None and words:
        try:
            matches = parse_money(words) == principal
        except ValueError:
            matches = None
            result.recovery_issues.append(
                ExtractionRecovery(
                    field="fields.principal_in_words",
                    issue_codes=["money_words_unreadable"],
                    evidence=result.fields.principal_in_words.evidence,
                )
            )
        if matches is False:
            result.inconsistencies.append(
                Inconsistency(
                    type="words_vs_digits",
                    fields=["fields.principal_stated", "fields.principal_in_words"],
                    detail_code="WORDS_DIGITS_MISMATCH",
                )
            )
    received = result.fields.amount_received.value
    if principal is not None and received is not None and principal != received:
        result.inconsistencies.append(
            Inconsistency(
                type="stated_vs_received",
                fields=["fields.principal_stated", "fields.amount_received"],
                detail_code="RECEIVED_DIFFERS",
            )
        )
    result.unaccounted_amounts = find_unaccounted(result, knowledge.money_units)
    return result
