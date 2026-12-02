"""Code-owned intake explanations; no LLM calls and no legal conclusions."""

import json

from pydantic_core import to_jsonable_python

from app.contracts.explanation import (
    ConfirmationChange,
    FieldExplanation,
    IntakeExplanation,
    SourceReference,
)
from app.contracts.extraction import Repayment, ScheduleItem

HISTORY_LIMIT = 200
HISTORY_BYTES_LIMIT = 1_000_000


def encoded(value):
    return json.dumps(to_jsonable_python(value), ensure_ascii=False, sort_keys=True)


def previous_field(previous, name):
    if previous is None:
        return None, None
    if name == "repayment":
        schedule = previous.repayment_schedule
        if schedule.items:
            value = Repayment(schedule=[ScheduleItem(**x.model_dump()) for x in schedule.items])
            return value, schedule.source
        return None, schedule.source
    value = getattr(previous, "stated_interest" if name == "interest" else name, None)
    return (value.value, value.source) if value is not None else (None, None)


def selected(extraction, previous, overrides, name):
    original = getattr(extraction.fields, name)
    prev_value, prev_source = previous_field(previous, name)
    baseline = prev_value if prev_source is not None else original.value
    source = prev_source or "extracted"
    value = overrides.get(name, baseline)
    # A client re-sending the saved value has not made a new edit.
    if name in overrides and encoded(value) != encoded(baseline):
        source = "user_edited"
    return value, source


def component_paths(value, path):
    value = to_jsonable_python(value)
    if isinstance(value, dict):
        return tuple(p for k, v in value.items() for p in component_paths(v, f"{path}.{k}"))
    if isinstance(value, list):
        return tuple(p for i, v in enumerate(value) for p in component_paths(v, f"{path}[{i}]"))
    return (path,) if value is not None else ()


def field_explanation(extraction, name, value, source, *, version=None):
    original = getattr(extraction.fields, name)
    path = f"fields.{name}"
    locations = [original.evidence] if original.evidence else []
    # Existing source facts may supply additional context, never a replacement value.
    locations += [f.evidence for f in extraction.source_facts if f.field in (name, path)]
    sources = []
    clauses = {c.id: c for c in extraction.clauses}
    for loc in locations:
        clause = clauses.get(loc.clause_id)
        checked = bool(
            clause and loc.page in clause.pages and loc.quote and loc.quote in clause.text
        )
        record = SourceReference(
            extraction_id=extraction.extraction_id,
            evidence=loc,
            location_checked=checked,
            **next(
                (
                    {
                        "reading_method": p.method,
                        "reader_model": p.reader_model,
                        "image_sha256": p.image_sha256,
                    }
                    for p in extraction.page_readings
                    if p.page == loc.page
                ),
                {},
            ),
        )
        if record not in sources:
            sources.append(record)
    reasons = ["SOURCE_CONTEXT_ONLY"] if sources else ["SOURCE_UNAVAILABLE"]
    if any(not s.location_checked for s in sources):
        reasons.append("SOURCE_LOCATION_UNVERIFIED")
    if source == "user_edited":
        reasons.append("USER_VALUE_NOT_SOURCE_QUOTE")
    if source == "derived":
        reasons.append("CODE_DERIVED_REQUIRES_CONFIRMATION")
    if value is None:
        reasons.append("VALUE_UNAVAILABLE")
    if original.status != "found":
        reasons.append("SOURCE_NEEDS_REVIEW")
    if any(s.evidence.page in extraction.evidence_review_pages for s in sources):
        reasons.append("SOURCE_READING_NEEDS_REVIEW")
    if any(i.field == path or i.field.startswith(path + ".") for i in extraction.recovery_issues):
        reasons.append("FIELD_RECOVERED_NEEDS_REVIEW")
    dependencies = ()
    if source == "derived":
        if name == "amount_received":
            dependencies = ("fields.principal_stated", "money_items")
        elif name == "repayment":
            dependencies = ("fields.repayment.rule", "fields.disbursement_date")
    return FieldExplanation(
        path=path,
        extraction_id=extraction.extraction_id,
        original_value_json=encoded(original.value),
        current_value_json=encoded(value),
        source=source,
        changed_from_extraction=encoded(value) != encoded(original.value),
        source_text=original.raw_text,
        sources=tuple(sources),
        component_paths=component_paths(value, path),
        reason_codes=tuple(reasons),
        dependency_paths=dependencies,
        confirmed_version=version,
    )


def attach(extraction, classification, edits, previous, result):
    fields = []
    changes = (
        list(previous.intake_explanation.changes)
        if (previous and previous.intake_explanation)
        else []
    )
    for name in type(extraction.fields).model_fields:
        # principal_in_words is an intake-only check, not a confirmed business field.
        if name == "principal_in_words":
            continue
        value, source = previous_field(result, name)
        fields.append(field_explanation(extraction, name, value, source, version=result.version))
        before, _ = previous_field(previous, name)
        if previous is None:
            before = getattr(extraction.fields, name).value
        if encoded(before) != encoded(value):
            changes.append(
                ConfirmationChange(
                    version=result.version,
                    path=f"fields.{name}",
                    before_json=encoded(before),
                    after_json=encoded(value),
                    source=source,
                )
            )
    # Record confirmed fee facts and user dispositions without copying arbitrary free-text reasons.
    before_items = {m.id: m for m in previous.money_items} if previous else {}
    original_items = {m.id: m for m in extraction.money_items}
    for item in result.money_items:
        before = before_items.get(item.id) or original_items.get(item.id)
        before_json = encoded(before)
        after_json = encoded(item)
        if before_json != after_json:
            changes.append(
                ConfirmationChange(
                    version=result.version,
                    path=f"money_items[{item.id}]",
                    before_json=before_json,
                    after_json=after_json,
                    source=item.source,
                )
            )
    for item_id, before in before_items.items():
        if not any(item.id == item_id for item in result.money_items):
            changes.append(
                ConfirmationChange(
                    version=result.version,
                    path=f"money_items[{item_id}]",
                    before_json=encoded(before),
                    after_json="null",
                    source="user_edited",
                )
            )
    old = previous.intake_explanation if previous else None
    if previous and previous.lender_kind.value != result.lender_kind.value:
        changes.append(
            ConfirmationChange(
                version=result.version,
                path="lender_kind",
                before_json=encoded(previous.lender_kind.value),
                after_json=encoded(result.lender_kind.value),
                source="user_edited",
            )
        )
    old_decisions = json.loads(old.dispositions_json) if old else {}
    new_decisions = {
        d.id: {"action": d.action, "field": d.field, "reason_recorded": bool(d.reason.strip())}
        for d in edits.unaccounted_decisions
    }
    for key in sorted(old_decisions.keys() | new_decisions.keys()):
        before_json, after_json = encoded(old_decisions.get(key)), encoded(new_decisions.get(key))
        if before_json != after_json:
            changes.append(
                ConfirmationChange(
                    version=result.version,
                    path=f"unaccounted_amounts[{key}]",
                    before_json=before_json,
                    after_json=after_json,
                    source="user_edited",
                )
            )
    truncated = bool(old and old.history_truncated) or len(changes) > HISTORY_LIMIT
    changes = changes[-HISTORY_LIMIT:]
    size = sum(len(encoded(c).encode("utf-8")) for c in changes)
    while changes and size > HISTORY_BYTES_LIMIT:
        size -= len(encoded(changes.pop(0)).encode("utf-8"))
        truncated = True
    explanation = IntakeExplanation(
        extraction_id=extraction.extraction_id,
        confirmed_version=result.version,
        confirmed_hash=result.hash,
        classification_hash=classification.input_hash,
        fields=tuple(fields),
        changes=tuple(changes),
        dispositions_json=encoded(new_decisions),
        history_truncated=truncated,
        history_complete=old.history_complete if old else previous is None,
    )
    return result.model_copy(update={"intake_explanation": explanation})
