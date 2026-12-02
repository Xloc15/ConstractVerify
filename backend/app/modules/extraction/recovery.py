"""Isolate bad proposals after repair; fees require explicit user resolution.
Scope signals without evidence remain unverified.

Never retain an invalid value, invent a quote, or silently drop a fee. Recovery
requires code-owned source clauses and a valid compact envelope. Provider/network,
unreadable pages, ungrounded fees and malformed JSON remain explicit errors.
"""

from collections import defaultdict

from pydantic import ValidationError

from app.contracts.extraction import ExtractionRecovery

from .adapter import convert, evidence
from .diagnostics import ExtractionIssue, issues_for


def recover_fields(raw):
    empty = raw.model_copy(deep=True, update={"fields": [], "money_items": [], "signals": []})
    issues = []
    for collection in ("money_items", "signals"):
        accepted_items = []
        for i, item in enumerate(getattr(raw, collection)):
            path = f"{'contract_type_signals' if collection == 'signals' else collection}.{i}"
            try:
                convert(
                    empty.model_copy(deep=True, update={collection: [item.model_copy(deep=True)]})
                )
                accepted_items.append(item)
            except (ValueError, ValidationError) as exc:
                codes = sorted({issue["type"] for issue in issues_for(exc)})
                loc = None
                if collection == "money_items":
                    # Invalid fee values become pending user decisions, never zero/omitted costs.
                    # If its location itself is ungrounded we cannot safely offer this recovery.
                    loc = evidence(raw, item, path)
                issues.append(
                    ExtractionRecovery(
                        field=path,
                        issue_codes=codes,
                        page=loc["page"] if loc else None,
                        evidence=loc,
                    )
                )
        empty = empty.model_copy(update={collection: accepted_items})
    convert(empty)
    groups = defaultdict(list)
    for field in raw.fields:
        groups[field.path].append(field)
    accepted = []
    for path, items in groups.items():
        try:
            if len(items) > 1:
                raise ExtractionIssue("duplicate_field", path)
            convert(
                empty.model_copy(deep=True, update={"fields": [items[0].model_copy(deep=True)]})
            )
            accepted.append(items[0])
            continue
        except (ValidationError, ValueError) as exc:
            codes = sorted({issue["type"] for issue in issues_for(exc)})
        # Keep a source-grounded unknown instead of an unvalidated numeric/object value.
        replacement, page = None, None
        for item in items:
            candidate = item.model_copy(
                deep=True,
                update={
                    "value_json": "null",
                    "status": "ambiguous",
                    "data_state": "conflicting" if len(items) > 1 else "partial",
                },
            )
            try:
                validated = convert(empty.model_copy(deep=True, update={"fields": [candidate]}))
                target = validated
                for key in path.split("."):
                    target = getattr(target, key)
                if target.evidence is not None:
                    replacement, page = candidate, target.evidence.page
                    break
            except (ValidationError, ValueError):
                continue
        if replacement is not None:
            accepted.append(replacement)
        issues.append(ExtractionRecovery(field=path, issue_codes=codes, page=page))
    result = convert(empty.model_copy(deep=True, update={"fields": accepted}))
    return result, issues
