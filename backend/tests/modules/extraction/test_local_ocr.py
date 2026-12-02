import json
from dataclasses import replace
from types import SimpleNamespace

import httpx
import pytest

from app.config import Settings
from app.contracts.errors import AppError
from app.modules.extraction import local_ocr, service
from app.modules.extraction.compact_schema import CompactFacts, ReadClause
from app.pipeline import factory
from app.platform.llm.fallback import FallbackLLM
from app.platform.llm.providers.gemini import GeminiClient
from app.platform.llm.replay import RecordingLLM, ReplayLLM


def facts():
    return dict(
        title_text=None,
        lender_id_number_present=False,
        borrower_id_number_present=False,
        fields=[],
        money_items=[],
        signals=[],
    )


def pages(tmp_path, count=6):
    result = []
    for i in range(count):
        p = tmp_path / f"{i}.jpg"
        p.write_bytes(b"fake image for mocked OCR")
        result.append(SimpleNamespace(page_no=i + 1, image_path=str(p)))
    return SimpleNamespace(total_pages=count, pages=result)


def test_page_ocr_retains_all_text_and_flags_low_confidence():
    lines = ["HỢP ĐỒNG VAY", "Điều 1: Số tiền còn trống", "Gốc 10.000.000 đồng", "Điều 2: Trả nợ"]
    items, low = local_ocr.page_clauses(
        SimpleNamespace(txts=lines, scores=[0.99, 0.99, 0.7, 0.99]), 3
    )
    assert all(any(text in c.text for c in items) for text in lines)
    assert {c.page for c in items} == {3}
    assert low == {2: ["Gốc 10.000.000 đồng"]}


@pytest.mark.parametrize("lines,scores", [([], []), (["Giấy không đọc rõ"], [0.1])])
def test_unreadable_page_is_not_silently_omitted(lines, scores):
    with pytest.raises(AppError, match="OCR_PAGE_UNREADABLE"):
        local_ocr.page_clauses(SimpleNamespace(txts=lines, scores=scores), 2)


def test_ocr_failure_never_sends_incomplete_pages_to_llm(tmp_path, kb, monkeypatch):
    class Engine:
        calls = 0

        def __call__(self, path):
            self.calls += 1
            return SimpleNamespace(
                txts=["Điều khoản có chữ"] if self.calls == 1 else [],
                scores=[0.99] if self.calls == 1 else [],
            )

    monkeypatch.setattr(local_ocr, "_get_engine", lambda: Engine())
    client = SimpleNamespace(ocr_extraction=True)
    with pytest.raises(AppError, match="OCR_PAGE_UNREADABLE") as error:
        service.run(pages(tmp_path, 2), client, kb)
    assert error.value.detail["page"] == 2


def test_ocr_blank_contract_record_replay_and_no_transcription(tmp_path, kb, monkeypatch):
    clauses = [
        ReadClause(
            page=i, kind="article", text=f"Trang {i}: Tiền vay [...] đồng. Điều khoản có sẵn."
        )
        for i in range(1, 7)
    ]
    monkeypatch.setattr(service, "read_pages", lambda _: (clauses, {}))
    calls = []

    class Client:
        ocr_extraction = True
        model = "test"

        def complete(self, **kw):
            calls.append(kw)
            assert kw["response_model"] is CompactFacts
            assert "clauses" not in kw["response_model"].model_fields
            return CompactFacts(**facts())

    inputs = pages(tmp_path)
    directory = tmp_path / "replay"
    output = service.run(inputs, RecordingLLM(Client(), directory), kb)
    assert output.meta.prompt_version == "extract.v3"
    assert {p for c in output.clauses for p in c.pages} == set(range(1, 7))
    assert output.fields.principal_stated.value is None
    assert output.fields.amount_received.value is None
    replay = ReplayLLM(directory)
    assert replay.ocr_extraction
    assert service.run(inputs, replay, kb).fields == output.fields
    assert len(calls) == 1
    assert calls[0]["images"] == []


def test_bad_quote_value_rejected_but_readable_document_retained_after_repair(
    tmp_path, kb, monkeypatch
):
    monkeypatch.setattr(
        service,
        "read_pages",
        lambda _: ([ReadClause(page=1, kind="article", text="Số tiền chưa điền")], {}),
    )

    class Client:
        ocr_extraction = True
        model = "test"
        calls = 0

        def complete(self, **kw):
            self.calls += 1
            data = facts()
            data["fields"] = [
                dict(
                    path="fields.principal_stated",
                    value_json="1000",
                    clause=1,
                    quote="Bịa số",
                    status="found",
                )
            ]
            return CompactFacts(**data)

    client = Client()
    output = service.run(pages(tmp_path, 1), client, kb)
    assert client.calls == 2
    assert output.fields.principal_stated.value is None
    assert output.fields.principal_stated.evidence is None
    assert output.clauses[0].text == "Số tiền chưa điền"
    assert output.recovery_issues[0].issue_codes == ["quote_not_substring"]
    assert output.recovery_issues[0].page is None


def test_uncertain_ocr_cannot_produce_found_field(tmp_path, kb, monkeypatch):
    monkeypatch.setattr(
        service,
        "read_pages",
        lambda _: (
            [ReadClause(page=1, kind="article", text="Tiền gốc 1000 đồng")],
            {1: ["Tiền gốc 1000 đồng"]},
        ),
    )

    class Client:
        ocr_extraction = True
        model = "test"

        def complete(self, **kw):
            data = facts()
            data["fields"] = [
                dict(
                    path="fields.principal_stated",
                    value_json="1000",
                    clause=1,
                    quote="Tiền gốc 1000 đồng",
                    status="found",
                )
            ]
            return CompactFacts(**data)

    output = service.run(pages(tmp_path, 1), Client(), kb)
    assert output.fields.principal_stated.status == "ambiguous"


def test_factory_ocr_transport_and_no_key(monkeypatch):
    config = replace(
        Settings(),
        extraction_transport="ocr",
        vision_llm="gemini_native:test",
        llm_env={"GEMINI_API_KEY": "test"},
        record_replay=False,
    )
    assert factory._real(config, "vision").ocr_extraction
    assert not factory._real(replace(config, text_llm="gemini_native:test"), "text").ocr_extraction
    assert factory._real(replace(config, llm_env={}), "vision") is None


@pytest.mark.parametrize(
    "reason,code",
    [
        ("RECITATION", "VISION_RECITATION"),
        ("SAFETY", "VISION_CONTENT_BLOCKED"),
        ("MAX_TOKENS", "VISION_OUTPUT_LIMIT"),
        ("OTHER", "VISION_NO_OUTPUT"),
    ],
)
def test_gemini_finish_reason_diagnosis_without_raw_content(reason, code, caplog):
    payload = {"candidates": [{"finishReason": reason, "finishMessage": "secret-body"}]}
    with httpx.Client(
        transport=httpx.MockTransport(lambda _: httpx.Response(200, json=payload))
    ) as http:
        client = GeminiClient(api_key="secret-key", model="test", client=http)
        with pytest.raises(AppError) as error:
            client.complete(prompt="private prompt", response_model=CompactFacts)
    assert error.value.code == code
    assert "secret" not in caplog.text
    assert "private prompt" not in caplog.text
    assert "secret" not in json.dumps(error.value.detail)


def test_refusal_is_not_routed_to_another_provider():
    class Blocked:
        label = "blocked"

        def complete(self, **kw):
            raise AppError("VISION_RECITATION", "blocked")

    class Next:
        label = "next"

        def complete(self, **kw):
            pytest.fail("Content refusal must not trigger vendor fallback")

    with pytest.raises(AppError, match="VISION_RECITATION"):
        FallbackLLM([Blocked(), Next()]).complete(prompt="test", response_model=CompactFacts)


def test_weak_unrelated_line_does_not_downgrade_clear_amount(tmp_path, kb, monkeypatch):
    monkeypatch.setattr(
        service,
        "read_pages",
        lambda _: (
            [ReadClause(page=1, kind="article", text="Logo khó đọc\nTiền gốc 1000 đồng")],
            {1: ["Logo khó đọc"]},
        ),
    )

    class Client:
        ocr_extraction = True
        model = "test"

        def complete(self, **kw):
            data = facts()
            data["fields"] = [
                dict(
                    path="fields.principal_stated",
                    value_json="1000",
                    clause=1,
                    quote="Tiền gốc 1000 đồng",
                    status="found",
                )
            ]
            return CompactFacts(**data)

    assert service.run(pages(tmp_path, 1), Client(), kb).fields.principal_stated.status == "found"


def test_empty_candidate_with_prompt_feedback_reports_blocked():
    payload = {"promptFeedback": {"blockReason": "SAFETY", "blockReasonMessage": "secret"}}
    with httpx.Client(
        transport=httpx.MockTransport(lambda _: httpx.Response(200, json=payload))
    ) as http:
        with pytest.raises(AppError, match="VISION_CONTENT_BLOCKED"):
            GeminiClient(api_key="test", model="test", client=http).complete(
                prompt="test", response_model=CompactFacts
            )


def test_ocr_text_only_can_use_groq_after_gemini_timeout(tmp_path, kb, monkeypatch):
    monkeypatch.setattr(
        service,
        "read_pages",
        lambda _: ([ReadClause(page=1, kind="article", text="Số tiền chưa điền")], {}),
    )
    seen = []

    class Timeout:
        label = "gemini_native:test"

        def complete(self, **kw):
            seen.append(("gemini", kw["images"]))
            raise AppError("VISION_TIMEOUT", "timeout")

    class Backup:
        label = "groq:test"

        def complete(self, **kw):
            seen.append(("groq", kw["images"]))
            return CompactFacts(**facts())

    llm = FallbackLLM([Timeout(), Backup()])
    llm.ocr_extraction = True
    output = service.run(pages(tmp_path, 1), llm, kb)
    assert output.fields.principal_stated.value is None
    assert seen == [("gemini", []), ("groq", [])]
    assert output.meta.model == "groq:test"
