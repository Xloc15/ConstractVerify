from types import SimpleNamespace

import httpx
import openai
import pytest

from app.api.errors import status_for
from app.contracts.errors import AppError
from app.modules.extraction.raw_schema import VisionExtraction
from app.platform.llm.providers.openai import OpenAIVisionClient


def test_provider_passes_images_schema_and_disables_storage(tmp_path):
    image = tmp_path / "test.jpg"
    image.write_bytes(b"test-image")
    calls = []
    marker = object()

    def parse(**kwargs):
        calls.append(kwargs)
        return SimpleNamespace(output_parsed=marker)

    sdk = SimpleNamespace(responses=SimpleNamespace(parse=parse))
    client = OpenAIVisionClient(api_key="offline-test-only", model="test-model", client=sdk)
    assert (
        client.complete(prompt="extract", images=[str(image)], response_model=VisionExtraction)
        is marker
    )
    assert calls[0]["store"] is False
    assert calls[0]["text_format"] is VisionExtraction
    assert calls[0]["input"][0]["content"][1]["image_url"].startswith("data:image/jpeg;base64,")


def test_missing_configuration_is_not_fake_success():
    with pytest.raises(AppError, match="VISION_NOT_CONFIGURED"):
        OpenAIVisionClient(api_key="", model="test")


_REQUEST = httpx.Request("POST", "https://api.openai.test/v1/responses")


def _status(cls, code):
    return cls("boom", response=httpx.Response(code, request=_REQUEST), body=None)


@pytest.mark.parametrize(
    ("exc", "code"),
    [
        (_status(openai.AuthenticationError, 401), "LLM_AUTH_ERROR"),
        (_status(openai.PermissionDeniedError, 403), "LLM_AUTH_ERROR"),
        (_status(openai.NotFoundError, 404), "LLM_BAD_REQUEST"),
        (_status(openai.BadRequestError, 400), "LLM_BAD_REQUEST"),
        (_status(openai.RateLimitError, 429), "LLM_RATE_LIMITED"),
        (_status(openai.InternalServerError, 500), "LLM_API_ERROR"),
        (openai.APITimeoutError(request=_REQUEST), "LLM_TIMEOUT"),
        (openai.APIConnectionError(request=_REQUEST), "LLM_CONNECTION_ERROR"),
        (
            openai.LengthFinishReasonError(completion=SimpleNamespace(usage=None)),
            "LLM_OUTPUT_TRUNCATED",
        ),
        (openai.ContentFilterFinishReasonError(), "LLM_CONTENT_FILTERED"),
    ],
)
def test_sdk_errors_become_app_errors_with_503(exc, code):
    def parse(**kwargs):
        raise exc

    sdk = SimpleNamespace(responses=SimpleNamespace(parse=parse))
    client = OpenAIVisionClient(api_key="offline-test-only", model="test-model", client=sdk)
    with pytest.raises(AppError) as info:
        client.complete(prompt="p", images=[], response_model=VisionExtraction)
    assert info.value.code == code
    assert info.value.detail["error_type"] == type(exc).__name__
    assert status_for(code) == 503


def test_empty_output_is_an_error():
    sdk = SimpleNamespace(
        responses=SimpleNamespace(parse=lambda **_: SimpleNamespace(output_parsed=None))
    )
    client = OpenAIVisionClient(api_key="offline-test-only", model="test-model", client=sdk)
    with pytest.raises(AppError, match="LLM_NO_OUTPUT"):
        client.complete(prompt="p", images=[], response_model=VisionExtraction)


def test_real_sdk_client_gets_timeout_and_retries():
    client = OpenAIVisionClient(api_key="offline-test-only", model="m", timeout=7, max_retries=3)
    assert client.client.max_retries == 3
    assert client.client.timeout == 7
