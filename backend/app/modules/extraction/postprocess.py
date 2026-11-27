from datetime import UTC, datetime
from uuid import uuid4

from app.contracts.extraction import ExtractionResult, Inconsistency, MissingItem
from app.contracts.intake import IntakeKnowledge

from .coverage import find_unaccounted
from .pii import redact
from .raw_schema import VisionExtraction
from .vn_money import parse_money


def process(raw: VisionExtraction, knowledge: IntakeKnowledge, model: str) -> ExtractionResult:
    data = redact(raw.model_dump(mode="json"), knowledge.pii_patterns)
    result = ExtractionResult(
        **data,
        extraction_id=f"ex_{uuid4().hex}",
        meta={"model": model, "prompt_version": "extract.v1", "created_at": datetime.now(UTC)},
    )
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
            matches = False
        if not matches:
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
