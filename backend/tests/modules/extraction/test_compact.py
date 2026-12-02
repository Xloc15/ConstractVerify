import json
from contextlib import contextmanager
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


@contextmanager
def _gemini_run(kb, payload):
    calls = []

    def handle(request):
        calls.append(json.loads(request.content))
        return httpx.Response(
            200,
            json={
                "candidates": [
                    {"finishReason": "STOP", "content": {"parts": [{"text": json.dumps(payload)}]}}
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
        yield calls, lambda: run(pages, llm, kb)


def test_real_transport_repairs_then_isolates_one_bad_field(kb, caplog, monkeypatch):
    """Một trường sai sau hai lượt → trường đó thành "cần đối chiếu", hợp đồng vẫn đọc được."""
    from app.modules.extraction import service

    monkeypatch.setattr(service, "FIRST_PASS_MAX_ISSUES", -1)
    good, _ = transport()
    bad = json.loads(json.dumps(good))
    bad["fields"][0]["quote"] = "private-invalid-quote"
    path = bad["fields"][0]["path"]
    with _gemini_run(kb, bad) as (calls, go):
        result = go()
    assert len(calls) == 2
    assert "quote_not_substring" in calls[1]["contents"][0]["parts"][0]["text"]
    issue = next(i for i in result.recovery_issues if i.field == path)
    assert "quote_not_substring" in issue.issue_codes
    # Không giữ câu trích bịa: trường lỗi không mang bằng chứng không có trong văn bản.
    assert "private-invalid-quote" not in result.model_dump_json()
    assert "private-invalid-quote" not in caplog.text
    assert "private-key" not in caplog.text


def test_one_bad_field_is_isolated_without_repair_call(kb):
    """Tiết kiệm token: 1 trường lệch ở lượt 1 → tách ngay, không gọi lượt sửa (~15k token)."""
    good, _ = transport()
    bad = json.loads(json.dumps(good))
    bad["fields"][0]["quote"] = "private-invalid-quote"
    with _gemini_run(kb, bad) as (calls, go):
        result = go()
    assert len(calls) == 1
    assert [i.field for i in result.recovery_issues] == [bad["fields"][0]["path"]]


def test_many_bad_fields_still_trigger_repair(kb):
    good, _ = transport()
    assert len(good["fields"]) >= 3
    bad = json.loads(json.dumps(good))
    for item in bad["fields"][:3]:
        item["quote"] = "private-invalid-quote"
    with _gemini_run(kb, bad) as (calls, go):
        go()
    assert len(calls) == 2


def test_real_transport_ungrounded_fee_still_fails_safely(kb, caplog):
    """Khoản tiền không có bằng chứng không bao giờ bị bỏ im lặng: vẫn báo lỗi sau hai lượt."""
    good, _ = transport("case02_deduction")
    assert good["money_items"]
    bad = json.loads(json.dumps(good))
    bad["money_items"][0]["quote"] = "private-invalid-quote"
    with _gemini_run(kb, bad) as (calls, go), pytest.raises(AppError) as error:
        go()
    assert len(calls) == 2
    assert error.value.code == "EXTRACTION_SCHEMA_INVALID"
    assert error.value.detail["attempt"] == 2
    assert error.value.detail["trace_id"] in error.value.message_vi
    assert "private-invalid-quote" not in caplog.text
    assert "private-key" not in caplog.text


def test_fields_without_quote_are_treated_as_not_stated():
    """Trường "không thấy" dạng value_json=null, quote="" → bỏ, không làm hỏng lượt đọc."""
    data, _ = transport()
    data["fields"].append(
        {
            "path": "fields.breach_penalty",
            "value_json": None,
            "clause": 1,
            "quote": "",
            "status": "ambiguous",
        }
    )
    first = dict(data["fields"][0], value_json=None, status="ambiguous")
    data["fields"][0] = first
    parsed = CompactVision.model_validate(data)
    assert all(f.path != "fields.breach_penalty" for f in parsed.fields)
    assert parsed.fields[0].value_json == "null"
    convert(parsed)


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


def test_quote_in_other_clause_is_relocated_with_exact_source_text():
    """Model ghi nhầm số clause nhưng câu trích có thật ở đúng một clause khác → code trỏ lại."""
    data, _ = transport()
    item = data["fields"][0]
    source = data["clauses"][item["clause"] - 1]["text"]
    assert item["quote"] in source
    wrong = 2 if item["clause"] == 1 else 1
    assert item["quote"] not in data["clauses"][wrong - 1]["text"]
    if len("".join(item["quote"].split())) < 12:
        pytest.skip("câu trích mẫu quá ngắn để tự trỏ lại")
    right = item["clause"]
    item["clause"] = wrong
    # Model nối các dòng bằng khoảng trắng: code vẫn khớp và lấy lại đúng nguyên văn.
    item["quote"] = " ".join(item["quote"].split())
    result = convert(CompactVision.model_validate(data))
    target = result
    for key in item["path"].split("."):
        target = getattr(target, key)
    assert target.evidence.clause_id == f"c{right}"
    assert target.evidence.quote in source


def test_relocate_rejects_short_or_repeated_quotes():
    from types import SimpleNamespace as C

    from app.modules.extraction.adapter import relocate_quote

    clauses = [C(text="Lãi suất 1%/tháng trên dư nợ gốc"), C(text="Phạt 1%/tháng trên dư nợ gốc")]
    assert relocate_quote(clauses, "1%/tháng") is None  # quá ngắn
    assert relocate_quote(clauses, "1%/tháng trên dư nợ gốc") is None  # trùng hai clause
    assert relocate_quote(clauses, "Phạt 1%/tháng\ntrên dư nợ gốc") == (
        2,
        "Phạt 1%/tháng trên dư nợ gốc",
    )
