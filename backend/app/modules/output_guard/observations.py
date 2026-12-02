"""Template explanations with literal source data; no generated numeric facts."""

import re

from app.contracts.review import ReportObservation
from app.contracts.source_text import meaningful


def present(note, kb):
    evidence = [e for e in note.evidence if meaningful(e.quote)]
    if not evidence:
        return None
    text = "\n".join(e.quote for e in evidence)
    code = note.detail_code or ""
    template = kb.intake.templates.get("OBS_DETAIL_" + code)
    params = {k: v for k, v in note.params.items() if v in text}
    try:
        explanation = (
            template.format(**params)
            if template
            else kb.intake.templates["OBS_" + note.kind.upper()]
        )
    except KeyError:
        explanation = kb.intake.templates["OBS_" + note.kind.upper()]
    if note.kind == "prepayment_rule" and re.search(
        r"lãi.{0,30}tính đến thời điểm", text, re.S | re.I
    ):
        explanation += " " + kb.intake.templates["OBS_INTEREST_UNTIL_PAYMENT"]
    sources = []
    if code == "recall_purpose" and "purpose_recall" in kb.review_sources:
        sources.append(kb.review_sources["purpose_recall"])
    for identifier, source in kb.review_sources.items():
        if identifier != "purpose_recall" and identifier in text:
            sources.append(source)
    question = kb.intake.templates.get("OBS_QUESTION_" + code)
    return ReportObservation(
        kind=note.kind,
        subject=note.subject,
        owner=note.owner,
        group=note.group,
        block=note.block,
        explanation=explanation,
        impact=kb.intake.templates.get("OBS_IMPACT_" + code),
        questions=[question] if question else [],
        legal_context=sources,
        evidence=evidence,
        applicability=[e for e in note.applicability if meaningful(e.quote)],
    )
