"""Ngân sách thời gian chỉ áp cho vision_pages; mọi luồng đều lưu số đo từng lượt gọi."""

from types import SimpleNamespace

from test_compact import transport
from test_vision_pages import Client, setup

from app.modules.extraction.config import ExtractionConfig
from app.modules.extraction.service import run
from app.platform.llm.budget import active_budget, phase_for, provider_attempt, record_usage
from app.platform.llm.fallback import FallbackLLM


class Recording(Client):
    """Ghi lại việc có ngân sách đang hoạt động trong lúc gọi provider hay không."""

    def __init__(self, data):
        super().__init__(data)
        self.budget_active = []

    def complete(self, *, prompt, response_model, images=(), feedback=None):
        self.budget_active.append(active_budget())
        if response_model.__name__ == "CompactVision":
            self.calls.append(list(images))
            return response_model.model_validate(self.data)
        return super().complete(
            prompt=prompt, response_model=response_model, images=images, feedback=feedback
        )


def test_compact_runs_without_total_deadline_and_records_metrics(tmp_path, kb):
    data, _ = transport()
    pages, _, _ = setup(data, tmp_path)
    client = Recording(data)
    chain = FallbackLLM([client])
    result = run(pages, chain, kb, config=ExtractionConfig(transport="compact"))
    assert client.budget_active == [False]
    (row,) = result.meta.llm_metrics
    assert row["step"] == "extract" and row["phase"] == "ok"
    assert row["fallback_index"] == 0 and row["outcome"] == "accepted"
    assert {"prompt_tokens", "completion_tokens", "reasoning_tokens", "ms"} <= set(row)


def test_vision_pages_runs_inside_budget_and_tags_steps(tmp_path, kb):
    data, _ = transport()
    pages, _, _ = setup(data, tmp_path)
    vision, facts = Recording(data), Recording(data)
    chain = FallbackLLM([vision])
    result = run(
        pages,
        chain,
        kb,
        config=ExtractionConfig(transport="vision_pages"),
        facts_llm=FallbackLLM([facts]),
    )
    assert all(vision.budget_active) and all(facts.budget_active)
    assert {r["step"] for r in result.meta.llm_metrics} == {"extract_facts"}
    for page in result.page_readings:
        assert {m["step"] for m in page.reader_metrics} == {"read_page"}


def test_default_extraction_config_matches_system_default():
    assert ExtractionConfig().transport == "compact"


def test_phase_separates_request_response_and_schema_errors():
    assert phase_for("accepted") == "ok"
    assert phase_for("LLM_TIMEOUT") == "request"
    assert phase_for("LLM_RATE_LIMITED") == "request"
    assert phase_for("LLM_OUTPUT_TRUNCATED") == "response"
    assert phase_for("LLM_NO_OUTPUT") == "response"
    assert phase_for("INVALID_SCHEMA") == "validate"


def test_reasoning_tokens_are_recorded_from_openai_and_gemini_usage():
    from app.platform.llm.budget import _usage

    with provider_attempt():
        record_usage(
            SimpleNamespace(
                prompt_tokens=10,
                completion_tokens=20,
                completion_tokens_details=SimpleNamespace(reasoning_tokens=7),
            )
        )
        assert _usage.get()["reasoning_tokens"] == 7
    with provider_attempt():
        record_usage({"promptTokenCount": 3, "candidatesTokenCount": 4, "thoughtsTokenCount": 5})
        assert _usage.get() == {"prompt_tokens": 3, "completion_tokens": 4, "reasoning_tokens": 5}
