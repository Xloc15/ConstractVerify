"""Safe error metadata: no document values, quotes, raw errors, or provider body."""

import json
import logging

from pydantic import ValidationError

from .raw_schema import VisionExtraction

log = logging.getLogger(__name__)


class ExtractionIssue(ValueError):
    def __init__(self, code: str, path: str):
        super().__init__(code)
        self.code, self.path = code, path


def _schema_names(node):
    names = set()
    if isinstance(node, dict):
        names.update(node.get("properties", {}))
        for value in node.values():
            names.update(_schema_names(value))
    elif isinstance(node, list):
        for value in node:
            names.update(_schema_names(value))
    return names


KNOWN = _schema_names(VisionExtraction.model_json_schema()) | {
    "path",
    "value_json",
    "data_json",
    "clause",
    "signals",
    "lender_id_number_present",
    "borrower_id_number_present",
}


def issues_for(exc):
    if isinstance(exc, ExtractionIssue):
        return [{"type": exc.code, "path": exc.path}]
    if isinstance(exc, ValidationError):
        return [
            {
                "type": e["type"],
                "path": ".".join(
                    str(x) if isinstance(x, int) or x in KNOWN else "<field>" for x in e["loc"]
                )
                or "$",
            }
            for e in exc.errors(include_input=False, include_context=False, include_url=False)[:12]
        ]
    return [{"type": "invalid_data", "path": "$"}]


def record(trace_id, stage, attempt, exc):
    detail = {"trace_id": trace_id, "stage": stage, "attempt": attempt, "issues": issues_for(exc)}
    log.warning("extraction_validation_failed %s", json.dumps(detail, ensure_ascii=True))
    return detail
