"""Hồi quy: client SDK thật (không phải client giả) chạy trong lúc có budget vision_pages.

Trước đây `self.client.timeout.read` văng AttributeError vì OpenAI SDK giữ timeout dạng float,
nên mọi lượt gọi ở vision_pages hỏng ngay (EXTRACTION_INTERNAL_ERROR). Test giả không bắt được
vì `isinstance(self.client, OpenAI)` sai với client giả.
"""

import json

import httpx
import pytest
from openai import OpenAI
from pydantic import BaseModel

from app.platform.llm.budget import configured_timeout, scope
from app.platform.llm.providers.chat_compatible import ChatCompletionsClient


class Answer(BaseModel):
    ok: bool


@pytest.mark.parametrize(
    ("value", "expected"),
    [(120, 120.0), (45.5, 45.5), (httpx.Timeout(30.0), 30.0), (None, 60.0), (0, 60.0)],
)
def test_configured_timeout_accepts_float_and_httpx_timeout(value, expected):
    assert configured_timeout(value) == expected


def _sdk_client(seen: list):
    def handle(request: httpx.Request) -> httpx.Response:
        seen.append(request.extensions.get("timeout", {}))
        return httpx.Response(
            200,
            json={
                "id": "x",
                "object": "chat.completion",
                "created": 0,
                "model": "m",
                "choices": [
                    {
                        "index": 0,
                        "finish_reason": "stop",
                        "message": {"role": "assistant", "content": json.dumps({"ok": True})},
                    }
                ],
                "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2},
            },
        )

    return OpenAI(
        api_key="k",
        base_url="https://example.invalid/v1",
        timeout=120.0,
        max_retries=0,
        http_client=httpx.Client(transport=httpx.MockTransport(handle)),
    )


def test_real_sdk_client_works_inside_vision_budget():
    seen: list = []
    client = ChatCompletionsClient(
        api_key="k", model="m", base_url="https://example.invalid/v1", client=_sdk_client(seen)
    )
    with scope(4, 30):
        result = client.complete(prompt="p", response_model=Answer)
    assert result.ok is True
    # Budget 30 giây phải giới hạn timeout 120 giây của nhà cung cấp.
    assert seen and 0 < seen[0]["read"] <= 30
