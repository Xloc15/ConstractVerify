import json

import httpx
import pytest

from app.contracts.errors import AppError
from app.modules.extraction.compact_schema import CompactFacts
from app.platform.llm.fallback import FallbackLLM
from app.platform.llm.providers.gemini import GeminiClient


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


def test_empty_candidate_with_prompt_feedback_reports_blocked():
    payload = {"promptFeedback": {"blockReason": "SAFETY", "blockReasonMessage": "secret"}}
    with httpx.Client(
        transport=httpx.MockTransport(lambda _: httpx.Response(200, json=payload))
    ) as http:
        with pytest.raises(AppError, match="VISION_CONTENT_BLOCKED"):
            GeminiClient(api_key="test", model="test", client=http).complete(
                prompt="test", response_model=CompactFacts
            )
