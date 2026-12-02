import base64
import json
from dataclasses import replace
from pathlib import Path

import httpx
import pytest
from pydantic import BaseModel, ConfigDict, ValidationError

from app.config import Settings
from app.contracts.errors import AppError
from app.modules.extraction.raw_schema import VisionExtraction
from app.pipeline import factory
from app.platform.llm.providers.gemini import GeminiClient, generation_schema


class Output(BaseModel):
    model_config = ConfigDict(extra="forbid")
    amount: int


def response(data):
    return {
        "candidates": [
            {
                "finishReason": "STOP",
                "content": {
                    "parts": [{"text": json.dumps(data)}],
                },
            }
        ]
    }


def test_native_multimodal_request_and_full_schema(tmp_path):
    image = tmp_path / "one.jpg"
    image.write_bytes(b"offline-image")
    fixture = Path(__file__).parents[2] / "fixtures/cases/case02_deduction/vision.json"
    raw = json.loads(fixture.read_text(encoding="utf-8"))
    seen = []

    def handle(request):
        seen.append(request)
        return httpx.Response(200, json=response(raw))

    with httpx.Client(transport=httpx.MockTransport(handle)) as http:
        provider = GeminiClient(api_key="test-key", model="gemini-test", client=http)
        parsed = provider.complete(
            prompt="extract",
            feedback="repair",
            images=[str(image)],
            response_model=VisionExtraction,
        )
    assert parsed.fields.principal_stated.value == 10_000_000
    request = seen[0]
    assert request.headers["x-goog-api-key"] == "test-key"
    assert "test-key" not in str(request.url)
    body = json.loads(request.content)
    assert "test-key" not in request.content.decode()
    assert body["generationConfig"]["responseJsonSchema"] == generation_schema(VisionExtraction)
    assert "candidateCount" not in body["generationConfig"]
    parts = body["contents"][0]["parts"]
    assert parts[0]["text"] == "extract\nrepair"
    assert base64.b64decode(parts[1]["inlineData"]["data"]) == b"offline-image"
    assert parts[1]["inlineData"]["mimeType"] == "image/jpeg"


@pytest.mark.parametrize(
    ("status", "code"),
    [
        (400, "VISION_INVALID_REQUEST"),
        (401, "VISION_AUTH_ERROR"),
        (403, "VISION_AUTH_ERROR"),
        (404, "VISION_MODEL_UNAVAILABLE"),
        (429, "VISION_RATE_LIMIT"),
        (503, "VISION_API_ERROR"),
    ],
)
def test_errors_are_sanitized_and_retry_is_bounded(status, code, monkeypatch):
    monkeypatch.setattr("app.platform.llm.providers.gemini.time.sleep", lambda _: None)
    calls = []

    def handle(request):
        calls.append(request)
        return httpx.Response(status, json={"error": {"message": "secret-body"}})

    with httpx.Client(transport=httpx.MockTransport(handle)) as http:
        client = GeminiClient(api_key="secret-key", model="test", client=http)
        with pytest.raises(AppError) as error:
            client.complete(prompt="text", response_model=Output)
    assert error.value.code == code
    assert "secret" not in str(error.value)
    assert len(calls) == (2 if status == 503 else 1)


@pytest.mark.parametrize("payload", [{}, {"candidates": [{"finishReason": "MAX_TOKENS"}]}])
def test_blocked_or_incomplete_is_not_success(payload):
    with httpx.Client(
        transport=httpx.MockTransport(lambda r: httpx.Response(200, json=payload))
    ) as http:
        with pytest.raises(AppError) as error:
            GeminiClient(api_key="key", model="test", client=http).complete(
                prompt="text", response_model=Output
            )
        assert error.value.code == (
            "VISION_OUTPUT_LIMIT" if payload.get("candidates") else "VISION_NO_OUTPUT"
        )


def test_local_validator_rejects_bad_json_shape_and_text_only_works():
    def handle(request):
        assert len(json.loads(request.content)["contents"][0]["parts"]) == 1
        return httpx.Response(200, json=response({"amount": "not-money"}))

    with httpx.Client(transport=httpx.MockTransport(handle)) as http:
        with pytest.raises(ValidationError):
            GeminiClient(api_key="key", model="test", client=http).complete(
                prompt="text only", response_model=Output
            )


def test_timeout_is_sanitized():
    def handle(request):
        raise httpx.ReadTimeout("sensitive detail", request=request)

    with httpx.Client(transport=httpx.MockTransport(handle)) as http:
        with pytest.raises(AppError) as error:
            GeminiClient(api_key="key", model="test", client=http).complete(
                prompt="text", response_model=Output
            )
        assert error.value.code == "VISION_TIMEOUT"
        assert "sensitive" not in str(error.value)


def test_missing_key_and_invalid_model_are_rejected():
    for key, model in [("", "test"), ("key", "../bad?key=oops"), ("key", "")]:
        with pytest.raises(AppError):
            GeminiClient(api_key=key, model=model)


def test_factory_uses_separate_gemini_credentials():
    settings = replace(
        Settings(),
        vision_llm="gemini_native:test",
        llm_env={"GEMINI_API_KEY": "gemini-test-key", "OPENAI_API_KEY": "openai-test-key"},
        record_replay=False,
    )
    chain = factory._real(settings, "vision")
    assert isinstance(chain.clients[0], GeminiClient)
    assert chain.clients[0]._api_key == "gemini-test-key"
    assert chain.compact_extraction
    assert factory._real(replace(settings, llm_env={}), "vision") is None


def test_settings_separate_vendor_and_demo_override(monkeypatch):
    monkeypatch.setenv("LLM_BACKEND", "gemini")
    monkeypatch.setenv("LLM_PROVIDER", "real")
    monkeypatch.setenv("GEMINI_API_KEY", "gemini-test")
    monkeypatch.setenv("GEMINI_VISION_MODEL", "gemini-test-model")
    monkeypatch.setenv("GEMINI_TEXT_MODEL", "")
    settings = Settings()
    assert settings.gemini_text_model == "gemini-test-model"
    assert settings.gemini_api_key == "gemini-test"
    assert settings.llm_backend == "gemini"
    assert replace(settings, demo_mode=True).provider == "replay"


@pytest.mark.parametrize(
    ("payload", "code"),
    [
        (
            {"error": {"message": "responseJsonSchema too complex secret-key"}},
            "VISION_SCHEMA_REJECTED",
        ),
        ({"error": {"details": [{"reason": "API_KEY_INVALID"}]}}, "VISION_AUTH_ERROR"),
        ({"error": None}, "VISION_INVALID_REQUEST"),
        ({"error": {"details": None}}, "VISION_INVALID_REQUEST"),
    ],
)
def test_bad_request_diagnostics_are_safe(payload, code):
    with httpx.Client(
        transport=httpx.MockTransport(lambda r: httpx.Response(400, json=payload))
    ) as http:
        with pytest.raises(AppError) as error:
            GeminiClient(api_key="secret-key", model="test", client=http).complete(
                prompt="private contract", response_model=Output
            )
    assert error.value.code == code
    assert error.value.detail == {"http_status": 400}
    assert "secret-key" not in error.value.message_vi
    assert "private contract" not in error.value.message_vi


@pytest.mark.parametrize("status", [502, 503, 504])
def test_transient_failure_recovers_once(status, monkeypatch):
    delays, calls = [], []
    monkeypatch.setattr("app.platform.llm.providers.gemini.time.sleep", delays.append)

    def handle(request):
        calls.append(request)
        return (
            httpx.Response(status)
            if len(calls) == 1
            else httpx.Response(200, json=response({"amount": 123}))
        )

    with httpx.Client(transport=httpx.MockTransport(handle)) as http:
        result = GeminiClient(api_key="key", model="test", client=http).complete(
            prompt="extract", response_model=Output
        )
    assert result.amount == 123
    assert len(calls) == 2 and 1 <= delays[0] <= 1.25
    assert calls[0].content == calls[1].content


@pytest.mark.parametrize("advice", ["30", "Mon, 30 Nov 2026 10:00:00 GMT"])
def test_long_retry_after_does_not_hang_or_retry(advice, monkeypatch):
    calls = []

    def handle(request):
        calls.append(request)
        return httpx.Response(503, headers={"Retry-After": advice})

    monkeypatch.setattr(
        "app.platform.llm.providers.gemini.time.sleep", lambda _: pytest.fail("must not sleep")
    )
    with httpx.Client(transport=httpx.MockTransport(handle)) as http:
        with pytest.raises(AppError):
            GeminiClient(api_key="key", model="test", client=http).complete(
                prompt="extract", response_model=Output
            )
    assert len(calls) == 1


@pytest.mark.parametrize(
    "payload",
    [
        None,
        [],
        {"candidates": {"wrong": 1}},
        {"candidates": [None]},
        {"candidates": [{"content": {"parts": [None]}}]},
    ],
)
def test_malformed_provider_payload_is_controlled(payload):
    with httpx.Client(
        transport=httpx.MockTransport(lambda r: httpx.Response(200, content=json.dumps(payload)))
    ) as http:
        with pytest.raises(AppError) as error:
            GeminiClient(api_key="key", model="test", client=http).complete(
                prompt="extract", response_model=Output
            )
    assert error.value.code == "VISION_NO_OUTPUT"


@pytest.mark.parametrize("timeout", [0, -1, 121, float("inf"), float("nan")])
def test_invalid_timeout_fails_before_request(timeout):
    with pytest.raises(AppError, match="VISION_NOT_CONFIGURED"):
        GeminiClient(api_key="test", model="test", timeout=timeout)


def test_vision_and_text_timeouts_are_separate(monkeypatch):
    monkeypatch.setenv("VISION_TIMEOUT_S", "75")
    settings = replace(
        Settings(),
        vision_llm="gemini_native:test",
        text_llm="gemini_native:test",
        llm_env={"GEMINI_API_KEY": "test"},
        llm_timeout_s=25,
        record_replay=False,
    )
    assert factory._real(settings, "vision").clients[0].timeout == 75
    assert factory._real(settings, "text").clients[0].timeout == 25


def test_generation_schema_preserves_shape_and_does_not_weaken_local_validation():
    from pydantic import Field

    class ConstrainedOutput(BaseModel):
        amount: int = Field(ge=0)
        title: str = Field(min_length=1)

    original = ConstrainedOutput.model_json_schema()
    sent = generation_schema(ConstrainedOutput)
    assert set(sent["properties"]) == {"amount", "title"}
    assert sent["required"] == original["required"]
    assert sent["properties"]["amount"] == {"type": "integer"}
    assert ConstrainedOutput.model_json_schema() == original
    with httpx.Client(
        transport=httpx.MockTransport(
            lambda r: httpx.Response(200, json=response({"amount": -1, "title": ""}))
        )
    ) as http:
        with pytest.raises(ValidationError):
            GeminiClient(api_key="test", model="test", client=http).complete(
                prompt="extract", response_model=ConstrainedOutput
            )


def test_complex_schema_falls_back_once_to_json_and_still_validates():
    calls = []

    def handle(request):
        body = json.loads(request.content)
        calls.append(body)
        if len(calls) == 1:
            return httpx.Response(
                400,
                json={
                    "error": {"message": "schema produces a constraint that has too many states"}
                },
            )
        assert body["generationConfig"]["responseMimeType"] == "application/json"
        assert "responseJsonSchema" not in body["generationConfig"]
        assert '"amount"' in body["contents"][0]["parts"][0]["text"]
        return httpx.Response(200, json=response({"amount": "not-a-number"}))

    with httpx.Client(transport=httpx.MockTransport(handle)) as http:
        with pytest.raises(ValidationError):
            GeminiClient(api_key="test", model="test", client=http).complete(
                prompt="read", response_model=Output
            )
    assert len(calls) == 2


def test_extraction_repair_receives_previous_invalid_json(kb):
    from types import SimpleNamespace

    from app.modules.extraction.service import run

    fixture = Path(__file__).parents[2] / "fixtures/cases/case01_clean/vision.json"
    good = json.loads(fixture.read_text(encoding="utf-8"))
    bad = json.loads(fixture.read_text(encoding="utf-8"))
    bad["parties"]["lender"]["kind_hint"] = {
        "value": "unknown",
        "status": "not_stated",
        "raw_text": None,
        "evidence": None,
        "confidence": None,
    }
    bad["fields"]["disbursement_date"]["value"] = "invalid-date"
    calls = []

    def handle(request):
        body = json.loads(request.content)
        calls.append(body)
        if len(calls) == 2:
            prompt = body["contents"][0]["parts"][0]["text"]
            assert json.dumps(bad) in prompt
            assert "disbursement_date" in prompt
        return httpx.Response(200, json=response(bad if len(calls) == 1 else good))

    with httpx.Client(transport=httpx.MockTransport(handle)) as http:
        client = GeminiClient(api_key="test", model="test", client=http)
        client.compact_extraction = False
        pages = SimpleNamespace(
            total_pages=1,
            pages=[
                SimpleNamespace(page_no=1, image_path=str(fixture.parent / "images/sample.png"))
            ],
        )
        result = run(pages, client, kb)
    assert result.fields.principal_stated.value == 10_000_000
    assert len(calls) == 2
