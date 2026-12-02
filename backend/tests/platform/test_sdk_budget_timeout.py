import json

import httpx
import pytest
from openai import OpenAI
from pydantic import BaseModel

from app.platform.llm.budget import scope
from app.platform.llm.providers.chat_compatible import ChatCompletionsClient


class Output(BaseModel):
    answer: int


@pytest.mark.parametrize("timeout", [60.0, httpx.Timeout(60.0)])
def test_real_sdk_timeout_shapes_with_active_budget(timeout):
    calls = []

    def respond(request):
        calls.append(request)
        return httpx.Response(
            200,
            json={
                "id": "test",
                "object": "chat.completion",
                "created": 0,
                "model": "test",
                "choices": [
                    {
                        "index": 0,
                        "message": {"role": "assistant", "content": json.dumps({"answer": 1})},
                        "finish_reason": "stop",
                    }
                ],
            },
        )

    with httpx.Client(transport=httpx.MockTransport(respond)) as http:
        sdk = OpenAI(
            api_key="test", base_url="https://test.invalid/v1", http_client=http, timeout=timeout
        )
        client = ChatCompletionsClient(
            api_key="test",
            model="test",
            base_url="https://test.invalid/v1",
            client=sdk,
            json_mode="json",
        )
        with scope(2, 10):
            assert client.complete(prompt="test", response_model=Output).answer == 1
    assert len(calls) == 1
    assert 0 < calls[0].extensions["timeout"]["read"] <= 10
