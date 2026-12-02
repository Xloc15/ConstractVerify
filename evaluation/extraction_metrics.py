"""Exact normalized values/statuses, not model self-reported confidence."""

import json

from app.contracts.extraction import ExtractionResult


def compare(actual: ExtractionResult, expected: ExtractionResult) -> dict:
    actual_fields = actual.fields.model_dump(mode="json")
    expected_fields = expected.fields.model_dump(mode="json")
    results = {}
    for name, value in expected_fields.items():
        read = actual_fields[name]
        results[name] = read["value"] == value["value"] and read["status"] == value["status"]

    # IDs/confidence/reasons can differ, economic facts must not.
    def money(items):
        return sorted(
            json.dumps(
                item.model_dump(
                    mode="json",
                    exclude={"id", "confidence", "nature", "nature_reason", "raw_text", "evidence"},
                ),
                ensure_ascii=False,
                sort_keys=True,
            )
            for item in items
        )

    results["money_items"] = money(actual.money_items) == money(expected.money_items)
    return {
        "correct": sum(results.values()),
        "total": len(results),
        "accuracy": sum(results.values()) / len(results),
        "fields": results,
    }
