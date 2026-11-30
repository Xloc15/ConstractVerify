import json
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest

from app.contracts.errors import AppError
from app.modules.extraction.adapter import convert
from app.modules.extraction.compact_schema import CompactVision
from app.modules.extraction.diagnostics import ExtractionIssue, issues_for
from app.modules.extraction.postprocess import process
from app.modules.extraction.raw_schema import VisionExtraction
from app.modules.extraction.service import run
from app.platform.llm.providers.gemini import GeminiClient

CASES = Path(__file__).parents[2] / "fixtures/cases"


def transport(case="case01_clean"):
    raw = json.loads((CASES / case / "vision.json").read_text(encoding="utf-8"))
    ids = {c["id"]: i for i, c in enumerate(raw["clauses"], 1)}
    data = {
        "title_text": raw["document"]["title_text"],
        "lender_id_number_present": raw["parties"]["lender"]["id_number_present"],
        "borrower_id_number_present": raw["parties"]["borrower"]["id_number_present"],
        "clauses": [
            {"page": c["pages"][0], "kind": c["kind"], "text": c["text"]} for c in raw["clauses"]
        ],
        "fields": [],
        "money_items": [],
        "signals": [],
    }
    for prefix, obj in [
        ("document", raw["document"]),
        ("parties.lender", raw["parties"]["lender"]),
        ("parties.borrower", raw["parties"]["borrower"]),
        ("fields", raw["fields"]),
    ]:
        for name, f in obj.items():
            if isinstance(f, dict) and f.get("status") != "not_stated":
                data["fields"].append(
                    {
                        "path": f"{prefix}.{name}",
                        "value_json": json.dumps(f["value"]),
                        "status": f["status"],
                        "clause": ids[f["evidence"]["clause_id"]],
                        "quote": f["evidence"]["quote"],
                    }
                )
    for m in raw["money_items"]:
        data["money_items"].append(
            {
                "data_json": json.dumps(
                    {
                        k: v
                        for k, v in m.items()
                        if k not in {"id", "evidence", "raw_text", "confidence"}
                    }
                ),
                "quote": m["evidence"]["quote"],
                "clause": ids[m["evidence"]["clause_id"]],
                "confidence": m["confidence"],
            }
        )
    for s in raw["contract_type_signals"]:
        data["signals"].append(
            {
                "code": s["code"],
                "clause": ids[s["evidence"]["clause_id"]],
                "quote": s["evidence"]["quote"],
            }
        )
    return data, raw


@pytest.mark.parametrize("case", [p.name for p in CASES.iterdir() if (p / "vision.json").exists()])
def test_compact_preserves_values_fees_and_missing(case, kb):
    data, original = transport(case)
    rebuilt = convert(CompactVision.model_validate(data))
    baseline = VisionExtraction.model_validate(original)
    for name in type(baseline.fields).model_fields:
        assert getattr(rebuilt.fields, name).value == getattr(baseline.fields, name).value
        assert getattr(rebuilt.fields, name).status == getattr(baseline.fields, name).status
    assert [m.amount for m in rebuilt.money_items] == [m.amount for m in baseline.money_items]
    assert [m.deducted_from_disbursement for m in rebuilt.money_items] == [
        m.deducted_from_disbursement for m in baseline.money_items
    ]
    assert (
        process(rebuilt, kb.intake, "test").fields.principal_stated.value
        == baseline.fields.principal_stated.value
    )


@pytest.mark.parametrize(
    "defect,code",
    [
        ("quote", "quote_not_substring"),
        ("reference", "clause_reference"),
        ("duplicate", "duplicate_field"),
        ("json", "invalid_value_json"),
    ],
)
def test_compact_rejects_bad_grounding_and_data(defect, code):
    data, _ = transport()
    if defect == "quote":
        data["fields"][0]["quote"] = "not in document"
    if defect == "reference":
        data["fields"][0]["clause"] = 99
    if defect == "duplicate":
        data["fields"].append(data["fields"][0])
    if defect == "json":
        data["fields"][0]["value_json"] = '{"x":1,"x":2}'
    with pytest.raises(ExtractionIssue, match=code):
        convert(CompactVision.model_validate(data))


def test_real_transport_path_repair_and_safe_final_error(kb, caplog):
    good, _ = transport()
    bad = json.loads(json.dumps(good))
    bad["fields"][0]["quote"] = "private-invalid-quote"
    calls = []

    def handle(request):
        body = json.loads(request.content)
        calls.append(body)
        return httpx.Response(
            200,
            json={
                "candidates": [
                    {"finishReason": "STOP", "content": {"parts": [{"text": json.dumps(bad)}]}}
                ]
            },
        )

    with httpx.Client(transport=httpx.MockTransport(handle)) as http:
        llm = GeminiClient(api_key="private-key", model="test", client=http)
        pages = SimpleNamespace(
            total_pages=1,
            pages=[
                SimpleNamespace(page_no=1, image_path=str(CASES / "case01_clean/images/sample.png"))
            ],
        )
        with pytest.raises(AppError) as error:
            run(pages, llm, kb)
    assert len(calls) == 2
    assert "quote_not_substring" in calls[1]["contents"][0]["parts"][0]["text"]
    assert error.value.detail["stage"] == "mapping"
    assert error.value.detail["attempt"] == 2
    assert error.value.detail["trace_id"] in error.value.message_vi
    assert "private-invalid-quote" not in caplog.text
    assert "private-key" not in caplog.text


def test_diagnostics_do_not_echo_unknown_field_names():
    from pydantic import ValidationError

    with pytest.raises(ValidationError) as exc:
        CompactVision.model_validate({"secret_document_field_123": 1})
    assert "secret_document_field_123" not in json.dumps(issues_for(exc.value))


def test_value_guide_does_not_reintroduce_code_owned_wrappers():
    from app.modules.extraction.adapter import value_guide

    guide = value_guide()
    assert not {"id", "evidence", "raw_text", "confidence"} & guide["money_item"].keys()
    assert "MoneyItem" not in guide["$defs"]
    assert "Evidence" not in guide["$defs"]
    assert not any(name.startswith("FieldValue") for name in guide["$defs"])
    assert "InterestTerms" in guide["$defs"]
