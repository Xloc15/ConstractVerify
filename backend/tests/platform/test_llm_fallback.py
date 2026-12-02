from types import SimpleNamespace

import pytest
from pydantic import BaseModel

from app.config import Settings
from app.contracts.errors import AppError
from app.pipeline.factory import llm_chain
from app.platform.llm.fallback import FallbackLLM
from app.platform.llm.providers.build import build_client, parse_chain
from app.platform.llm.providers.chat_compatible import ChatCompletionsClient
from app.platform.llm.providers.openai import OpenAIVisionClient


class Out(BaseModel):
    answer: str


class Scripted:
    """Client giả: mỗi lần gọi lấy phần tử tiếp theo của `script` (Exception thì raise)."""

    def __init__(self, label, *script):
        self.label = label
        self.script = list(script)
        self.calls = 0

    def complete(self, **kwargs):
        self.calls += 1
        item = self.script.pop(0)
        if isinstance(item, Exception):
            raise item
        return item


def rate_limited():
    return AppError("LLM_RATE_LIMITED", "hết lượt")


# ── parse_chain / build_client ──────────────────────────────────────


def test_parse_chain_keeps_colons_in_model_and_role_key_wins():
    env = {"GROQ_API_KEY": "g", "OPENROUTER_API_KEY": "o", "VISION_GROQ_API_KEY": "gv"}
    vision = parse_chain("vision", "groq:m1 , openrouter:org/model:free,", env)
    assert [(e.provider, e.model, e.api_key) for e in vision] == [
        ("groq", "m1", "gv"),
        ("openrouter", "org/model:free", "o"),
    ]
    text = parse_chain("text", "groq:m1", env)
    assert text[0].api_key == "g"


def test_missing_key_and_unknown_provider_need_base_url():
    [entry] = parse_chain("text", "cerebras:m", {"CEREBRAS_API_KEY": "k"})
    assert any("CEREBRAS_BASE_URL" in m for m in entry.missing())
    [entry] = parse_chain("text", "gemini:m", {})
    with pytest.raises(AppError, match="LLM_NOT_CONFIGURED"):
        build_client(entry)


def test_build_client_picks_api_style_by_provider():
    env = {"OPENAI_API_KEY": "k", "GROQ_API_KEY": "k", "X_API_KEY": "k", "X_BASE_URL": "http://x"}
    [openai_entry, groq, custom] = parse_chain("text", "openai:a, groq:b, x:c", env)
    assert isinstance(build_client(openai_entry), OpenAIVisionClient)
    groq_client = build_client(groq)
    assert isinstance(groq_client, ChatCompletionsClient)
    assert str(groq_client.client.base_url).startswith("https://api.groq.com")
    assert groq_client.label == "groq:b"
    assert str(build_client(custom).client.base_url).startswith("http://x")


def test_provider_timeout_overrides_global_timeout():
    env = {"FOSTA_API_KEY": "k", "FOSTA_TIMEOUT_S": "180", "GROQ_API_KEY": "k"}
    fosta, groq = parse_chain("vision", "fosta:a, groq:b", env)
    assert fosta.timeout_s == 180 and groq.timeout_s is None
    assert build_client(fosta, timeout=60).client.timeout == 180
    assert build_client(groq, timeout=60).client.timeout == 60


def test_llm_chain_skips_unconfigured_entries_and_disables_inner_retries():
    settings = Settings(text_llm="gemini:a, groq:b", llm_env={"GROQ_API_KEY": "k"})
    chain = llm_chain(settings, "text")
    assert [c.label for c in chain.clients] == ["groq:b"]
    assert llm_chain(Settings(vision_llm="", llm_env={}), "vision") is None

    settings = Settings(text_llm="groq:a, groq:b", llm_env={"GROQ_API_KEY": "k"})
    assert all(c.client.max_retries == 0 for c in llm_chain(settings, "text").clients)


# ── FallbackLLM ─────────────────────────────────────────────────────


def test_falls_back_on_rate_limit_and_reports_model_used():
    a = Scripted("a:1", rate_limited())
    b = Scripted("b:1", Out(answer="ok"))
    chain = FallbackLLM([a, b])
    assert chain.complete(prompt="p", response_model=Out).answer == "ok"
    assert chain.model == "b:1"


def test_cooldown_skips_exhausted_provider_then_retries_it_later():
    now = [0.0]
    a = Scripted("a:1", rate_limited(), Out(answer="a-back"))
    b = Scripted("b:1", Out(answer="b1"), Out(answer="b2"))
    chain = FallbackLLM([a, b], clock=lambda: now[0])
    chain.complete(prompt="p", response_model=Out)
    assert chain.complete(prompt="p", response_model=Out).answer == "b2"
    assert a.calls == 1  # đang cooldown → không gọi lại
    now[0] = 1000
    assert chain.complete(prompt="p", response_model=Out).answer == "a-back"


def test_schema_error_tries_next_provider_without_cooldown():
    from pydantic import ValidationError

    bad = ValidationError.from_exception_data("Out", [])
    a = Scripted("a:1", bad, Out(answer="a"))
    b = Scripted("b:1", Out(answer="b"))
    chain = FallbackLLM([a, b])
    assert chain.complete(prompt="p", response_model=Out).answer == "b"
    assert chain.complete(prompt="p", response_model=Out).answer == "a"


def test_all_failed_raises_summary_but_single_provider_keeps_original_error():
    chain = FallbackLLM([Scripted("a:1", rate_limited()), Scripted("b:1", rate_limited())])
    with pytest.raises(AppError) as info:
        chain.complete(prompt="p", response_model=Out)
    assert info.value.code == "LLM_ALL_PROVIDERS_FAILED"
    assert info.value.detail["tried"] == ["a:1", "b:1"]

    with pytest.raises(AppError, match="LLM_RATE_LIMITED"):
        FallbackLLM([Scripted("a:1", rate_limited())]).complete(prompt="p", response_model=Out)


# ── ChatCompletionsClient ───────────────────────────────────────────


def _chat_sdk(content, finish="stop", calls=None):
    def create(**kwargs):
        if calls is not None:
            calls.append(kwargs)
        message = SimpleNamespace(content=content)
        return SimpleNamespace(choices=[SimpleNamespace(message=message, finish_reason=finish)])

    return SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))


def _chat(json_mode, sdk):
    return ChatCompletionsClient(
        api_key="k", model="m", base_url="http://x", json_mode=json_mode, client=sdk
    )


def test_json_mode_sends_schema_in_prompt_and_parses_fenced_json(tmp_path):
    image = tmp_path / "a.jpg"
    image.write_bytes(b"img")
    calls = []
    client = _chat("json", _chat_sdk('```json\n{"answer": "ok"}\n```', calls=calls))
    assert client.complete(prompt="p", images=[str(image)], response_model=Out).answer == "ok"
    sent = calls[0]
    assert sent["response_format"] == {"type": "json_object"}
    parts = sent["messages"][0]["content"]
    assert '"answer"' in parts[0]["text"]  # schema nằm trong prompt
    assert parts[1]["image_url"]["url"].startswith("data:image/jpeg;base64,")


def test_prompt_mode_has_no_response_format():
    calls = []
    client = _chat("prompt", _chat_sdk('Đây: {"answer": "x"}', calls=calls))
    assert client.complete(prompt="p", response_model=Out).answer == "x"
    assert "response_format" not in calls[0]


def test_chat_truncated_and_empty_output_are_app_errors():
    with pytest.raises(AppError, match="LLM_OUTPUT_TRUNCATED"):
        _chat("json", _chat_sdk('{"ans', finish="length")).complete(prompt="p", response_model=Out)
    with pytest.raises(AppError, match="LLM_NO_OUTPUT"):
        _chat("json", _chat_sdk(None)).complete(prompt="p", response_model=Out)


def test_gemini_style_errors_read_message_from_list_body():
    import httpx
    import openai

    from app.platform.llm.providers.openai import _error_for

    request = httpx.Request("POST", "http://x")

    def gemini_400(message):
        body = [{"error": {"code": 400, "message": message, "status": "INVALID_ARGUMENT"}}]
        return openai.BadRequestError(
            "Error code: 400", response=httpx.Response(400, request=request), body=body
        )

    assert _error_for(gemini_400("API key not valid. Please pass a valid API key.")).code == (
        "LLM_AUTH_ERROR"
    )
    error = _error_for(gemini_400("models/x is not found"))
    assert error.code == "LLM_BAD_REQUEST"
    assert "api_message" not in error.detail
    assert error.detail["reason"] == "provider_rejected_request"


def test_invalid_json_mode_is_rejected():
    with pytest.raises(AppError):
        _chat("xml", _chat_sdk("{}"))


class _Overloaded:
    """Trả 503 `fails` lần rồi mới trả kết quả."""

    def __init__(self, label, fails, key="status_code"):
        self.label, self.fails, self.calls, self.key = label, fails, 0, key

    def complete(self, **_):
        self.calls += 1
        if self.calls <= self.fails:
            raise AppError("LLM_API_ERROR", "overloaded", {self.key: 503})
        return {"ok": self.label}


@pytest.mark.parametrize("key", ["status_code", "http_status"])
def test_overloaded_provider_is_retried_before_fallback(key):
    slept = []
    first, second = _Overloaded("a", 2, key), _Overloaded("b", 0)
    chain = FallbackLLM([first, second], sleep=slept.append)
    assert chain.complete(prompt="p", response_model=None) == {"ok": "a"}
    assert (first.calls, second.calls) == (3, 0)
    assert slept == [3, 8]


def test_persistent_overload_moves_to_next_provider():
    slept = []
    first, second = _Overloaded("a", 99), _Overloaded("b", 0)
    chain = FallbackLLM([first, second], sleep=slept.append)
    assert chain.complete(prompt="p", response_model=None) == {"ok": "b"}
    assert first.calls == 3 and len(slept) == 2


def test_non_overload_errors_are_not_retried():
    class Quota(_Overloaded):
        def complete(self, **_):
            self.calls += 1
            raise AppError("LLM_RATE_LIMITED", "quota", {"status_code": 429})

    slept = []
    first, second = Quota("a", 0), _Overloaded("b", 0)
    chain = FallbackLLM([first, second], sleep=slept.append)
    assert chain.complete(prompt="p", response_model=None) == {"ok": "b"}
    assert first.calls == 1 and slept == []
