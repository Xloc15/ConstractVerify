"""Reject unsupported typed facts without inventing replacements or legal conclusions."""

import re

from app.contracts.enums import FieldStatus
from app.contracts.extraction import ExtractionRecovery
from app.contracts.source_text import fold

from .structure import build


def apply(result):
    result.source_units, result.source_facts = build(result.clauses)
    from app.contracts.prepayment import normalize_prepayment

    prepayment = result.fields.prepayment
    if prepayment.value is not None:
        previous = prepayment.value
        normalized = normalize_prepayment(previous.model_dump(), prepayment.raw_text)
        prepayment.value = type(previous).model_validate(normalized)
        if previous.fee_kind == "none" and normalized["fee_kind"] == "unknown":
            prepayment.status, prepayment.data_state = FieldStatus.AMBIGUOUS, "partial"
    # Optional totals may come from another clause, but one field has one
    # evidence location. Drop unsupported optional components rather than
    # invent a calculation or silently claim they were extracted here.
    interest = result.fields.interest
    if interest.value is not None and interest.evidence:
        from .vn_money import parse_money

        quote = interest.evidence.quote or ""
        amounts = set()
        for match in re.finditer(
            r"(?<![\w.])\d+(?:\.\d{3})*(?:,\d+)?\s*(?:đồng|VND|đ)(?!\w)", quote, re.I
        ):
            try:
                amounts.add(parse_money(match.group()))
            except ValueError:
                pass
        updates = {
            key: None
            for key in ("amount", "total_amount")
            if getattr(interest.value, key) is not None
            and getattr(interest.value, key) not in amounts
        }
        if updates and interest.value.kind == "rate":
            interest.value = interest.value.model_copy(update=updates)
            result.recovery_issues.append(
                ExtractionRecovery(
                    field="fields.interest",
                    issue_codes=["unsupported_optional_interest_amount"],
                    evidence=interest.evidence,
                )
            )
    signatures = result.fields.signature_blocks
    if signatures.value is not None and signatures.evidence:
        text = fold(signatures.evidence.quote or "")
        labels = re.findall(r"dai dien ben\s+([a-z])\b", text)
        both = signatures.value.lender == "present" and signatures.value.borrower == "present"
        if both and len(labels) >= 2 and len(set(labels)) == 1:
            signatures.value = None
            signatures.status, signatures.data_state = FieldStatus.AMBIGUOUS, "conflicting"
            result.recovery_issues.append(
                ExtractionRecovery(
                    field="fields.signature_blocks",
                    issue_codes=["signature_party_conflict"],
                    evidence=signatures.evidence,
                )
            )
