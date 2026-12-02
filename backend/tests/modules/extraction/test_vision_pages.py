from types import SimpleNamespace

import pytest
from test_compact import transport

from app.contracts.errors import AppError
from app.modules.extraction.service import run
from app.modules.extraction.vision_reader import VisionPage, read_pages
from app.platform.llm.budget import scope
from app.platform.llm.fallback import FallbackLLM


class Client:
    label = "test:vision"

    def __init__(self, data, fail=False):
        self.data, self.fail, self.calls = data, fail, []

    def complete(self, *, prompt, response_model, images=(), feedback=None):
        self.calls.append(list(images))
        if self.fail:
            raise AppError("VISION_TIMEOUT", "timeout")
        if response_model is VisionPage:
            page = int(__import__("pathlib").Path(images[0]).stem[1:])
            return VisionPage(
                readable=True,
                blocks=[
                    {"text": c["text"], "uncertain": False}
                    for c in self.data["clauses"]
                    if c["page"] == page
                ],
            )
        return response_model.model_validate({k: v for k, v in self.data.items() if k != "clauses"})


def setup(data, tmp_path):
    pages = []
    for n in sorted({c["page"] for c in data["clauses"]}):
        path = tmp_path / f"p{n}.jpg"
        path.write_bytes(f"image{n}".encode())
        pages.append(SimpleNamespace(page_no=n, image_path=str(path)))
    client = Client(data)
    chain = FallbackLLM([client])
    chain.vision_pages_extraction = True
    return SimpleNamespace(pages=pages, total_pages=len(pages)), chain, client


@pytest.mark.parametrize("case", ["case01_clean", "case02_deduction", "case04_missing"])
def test_two_stage_preserves_facts_and_source(case, tmp_path, kb, monkeypatch):
    from app.modules.extraction import service

    assert not hasattr(service, "read_pages")
    data, raw = transport(case)
    pages, chain, client = setup(data, tmp_path)
    result = run(pages, chain, kb)
    assert result.fields.principal_stated.value == raw["fields"]["principal_stated"]["value"]
    assert [m.amount for m in result.money_items] == [m["amount"] for m in raw["money_items"]]
    assert len(client.calls) == len(pages.pages) + 1
    assert all(len(x) == 1 for x in client.calls[:-1]) and client.calls[-1] == []
    assert [p.page for p in result.page_readings] == [p.page_no for p in pages.pages]
    assert all(
        p.method == "vision" and p.reader_model == client.label and p.reader_attempts
        for p in result.page_readings
    )
    assert all("VISION_TRANSCRIPTION_UNVERIFIED" in p.quality_issues for p in result.page_readings)


def test_fallback_records_actual_reader(tmp_path):
    data, _ = transport()
    pages, chain, good = setup(data, tmp_path)
    bad = Client(data, True)
    bad.label = "bad:vision"
    chain = FallbackLLM([bad, good])
    with scope(26, 300):
        result = read_pages(pages, chain)
    assert result.readings[0].reader_attempts == [
        "bad:vision:VISION_TIMEOUT",
        "test:vision:accepted",
    ]


def test_budget_stops_before_another_provider(tmp_path, kb):
    data, _ = transport()
    pages, chain, client = setup(data, tmp_path)
    chain.request_max_calls = 1
    with pytest.raises(AppError) as e:
        run(pages, chain, kb)
    assert e.value.code == "VISION_BUDGET_EXHAUSTED" and len(client.calls) == 1


def test_unreadable_page_is_not_silently_dropped(tmp_path):
    data, _ = transport()
    pages, chain, client = setup(data, tmp_path)
    client.complete = lambda **kw: VisionPage(readable=False, blocks=[])
    with pytest.raises(AppError) as e:
        read_pages(pages, chain)
    assert e.value.code == "VISION_PAGE_UNREADABLE" and e.value.detail["page"] == 1


def test_capability_declaration_required():
    from app.config import Settings
    from app.pipeline.factory import llm_chain

    with pytest.raises(AppError) as e:
        llm_chain(
            Settings(
                extraction_transport="vision_pages",
                vision_llm="groq:text-only",
                vision_image_models="",
                llm_env={},
            ),
            "vision",
        )
    assert e.value.code == "VISION_CAPABILITY_REQUIRED"


@pytest.mark.parametrize("count", [1, 3, 6, 10])
def test_page_order_and_text_preserved(count, tmp_path):
    data, _ = transport()
    data["clauses"] = [
        {"page": n, "kind": "article", "text": f"Điều {n}. Không thu phí, 0 đồng. [...]"}
        for n in range(1, count + 1)
    ]
    pages, chain, client = setup(data, tmp_path)
    with scope(26, 300):
        result = read_pages(pages, chain)
    assert [c.page for c in result.clauses] == list(range(1, count + 1))
    assert [c.text for c in result.clauses] == [c["text"] for c in data["clauses"]]


def test_invalid_json_repair_is_bounded(tmp_path):
    data, _ = transport()
    pages, chain, client = setup(data, tmp_path)
    calls = []

    def invalid(**kwargs):
        calls.append(kwargs)
        return VisionPage.model_validate({"readable": True, "blocks": "invalid"})

    client.complete = invalid
    with pytest.raises(AppError) as e:
        read_pages(pages, chain)
    assert e.value.code == "VISION_PAGE_INVALID" and len(calls) == 2


def test_recording_does_not_persist_contract_text(tmp_path):
    from app.platform.llm.replay import RecordingLLM

    data, _ = transport()
    pages, chain, client = setup(data, tmp_path)
    recorded = RecordingLLM(chain, tmp_path / "cache")
    read_pages(pages, recorded)
    assert not (tmp_path / "cache").exists()


def test_uncertain_source_is_not_accepted_as_found(tmp_path, kb):
    data, _ = transport()
    pages, chain, client = setup(data, tmp_path)
    original = client.complete

    def complete(**kwargs):
        result = original(**kwargs)
        if isinstance(result, VisionPage):
            for block in result.blocks:
                block.uncertain = True
        return result

    client.complete = complete
    result = run(pages, chain, kb)
    assert result.fields.principal_stated.status != "found"
    assert result.evidence_review_pages == [1]


def test_budget_scope_is_reset_after_failure():
    from app.platform.llm.budget import consume_attempt, events

    with pytest.raises(AppError):
        with scope(1, 300):
            consume_attempt()
            consume_attempt()
    consume_attempt()
    assert events() == []


def test_xai_preserves_vision_origin(tmp_path, kb):
    from app.modules.confirm.provenance import field_explanation

    data, _ = transport()
    pages, chain, _ = setup(data, tmp_path)
    result = run(pages, chain, kb)
    explanation = field_explanation(
        result, "principal_stated", result.fields.principal_stated.value, "extracted"
    )
    assert explanation.sources[0].reading_method == "vision"
    assert explanation.sources[0].reader_model == "test:vision"
    assert explanation.sources[0].context_only
    assert len(explanation.sources[0].image_sha256) == 64


def test_text_only_model_dropped_from_vision_chain_with_warning(caplog):
    """2.3: model chỉ đọc chữ bị bỏ khỏi chuỗi ảnh nhưng phải có cảnh báo, không im lặng."""
    from app.config import Settings
    from app.pipeline.factory import llm_chain

    chain = llm_chain(
        Settings(
            extraction_transport="compact",
            vision_llm="groq:openai/gpt-oss-120b,gemini:gemini-3.5-flash-lite",
            llm_env={"GROQ_API_KEY": "x", "GEMINI_API_KEY": "y"},
        ),
        "vision",
    )
    assert [c.label for c in chain.clients] == ["gemini:gemini-3.5-flash-lite"]
    assert any("gpt-oss-120b" in r.getMessage() for r in caplog.records)
