from types import SimpleNamespace

import pytest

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
