from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from threading import Barrier
from types import SimpleNamespace

import httpx
import pytest
from pydantic import BaseModel, ValidationError

from app.config import Settings
from app.contracts.errors import AppError
from app.modules.extraction.adapter import convert
from app.modules.extraction.compact_schema import CompactVision
from app.modules.extraction.service import run
from app.pipeline.factory import _real
from app.platform.llm.fallback import FallbackLLM
from app.platform.llm.providers.gemini import GeminiClient
from app.platform.llm.replay import ReplayLLM


class Out(BaseModel):
    answer: str


def test_compact_crosses_factory_record_and_replay(tmp_path, kb, monkeypatch):
    import json

    from app.pipeline import factory

    payload = {
        "title_text": None,
        "lender_id_number_present": False,
        "borrower_id_number_present": False,
        "clauses": [{"page": 1, "kind": "note", "text": "Hợp đồng chưa điền số tiền."}],
        "fields": [],
        "money_items": [],
        "signals": [],
    }
    calls = []

    def respond(req):
        calls.append(req)
        return httpx.Response(
            200,
            json={
                "candidates": [
                    {"finishReason": "STOP", "content": {"parts": [{"text": json.dumps(payload)}]}}
                ]
            },
        )

    with httpx.Client(transport=httpx.MockTransport(respond)) as http:
        monkeypatch.setattr(
            factory,
            "build_client",
            lambda entry, **kw: _label(
                GeminiClient(api_key="test", model="test", client=http), entry.label
            ),
        )
        config = replace(
            Settings(),
            vision_llm="gemini_native:test",
            llm_env={"GEMINI_API_KEY": "k"},
            record_replay=True,
            replay_synthetic_only=True,
            replay_dir=tmp_path / "replay",
        )
        client = _real(config, "vision")
        image = tmp_path / "photo.jpg"
        image.write_bytes(b"test-photo")
        pages = SimpleNamespace(
            total_pages=1, pages=[SimpleNamespace(page_no=1, image_path=str(image))]
        )
        result = run(pages, client, kb)
        assert result.meta.prompt_version == "extract.v2"
        assert result.fields.principal_stated.value is None
        replay = ReplayLLM(config.replay_dir)
        assert replay.compact_extraction
        assert run(pages, replay, kb).fields == result.fields
        assert len(calls) == 1


def _label(client, label):
    client.label = label
    return client


def test_compact_cannot_silently_drop_invalid_found_value():
    data = CompactVision(
        title_text=None,
        lender_id_number_present=False,
        borrower_id_number_present=False,
        clauses=[{"page": 1, "kind": "note", "text": "Số tiền chưa rõ"}],
        fields=[
            {
                "path": "fields.principal_stated",
                "value_json": "null",
                "clause": 1,
                "quote": "Số tiền chưa rõ",
                "status": "found",
            }
        ],
        money_items=[],
        signals=[],
    )
    with pytest.raises(ValidationError):
        convert(data)


def test_chain_limits_configuration_and_explicit_chain_wins():
    from app.pipeline.factory import llm_chain

    cfg = replace(
        Settings(),
        vision_llm="groq:a",
        llm_env={"GROQ_API_KEY": "k"},
        llm_backend="gemini",
        gemini_api_key="legacy",
    )
    assert llm_chain(cfg, "vision").clients[0].label == "groq:a"
    with pytest.raises(AppError, match="LLM_CHAIN_TOO_LONG"):
        llm_chain(replace(cfg, vision_llm="groq:a,groq:b,groq:c,groq:d"), "vision")


def test_fallback_model_metadata_does_not_leak_between_concurrent_requests():
    barrier = Barrier(2)

    class Client:
        def __init__(self, label):
            self.label = label

        def complete(self, *, prompt, **kw):
            if self.label == "first" and prompt == "fallback":
                raise ValidationError.from_exception_data("Out", [])
            return Out(answer=self.label)

    chain = FallbackLLM([Client("first"), Client("second")])

    def request(prompt):
        result = chain.complete(prompt=prompt, response_model=Out)
        barrier.wait(timeout=5)
        return result.answer, chain.model

    with ThreadPoolExecutor(max_workers=2) as pool:
        a = pool.submit(request, "first")
        b = pool.submit(request, "fallback")
        assert a.result() == ("first", "first")
        assert b.result() == ("second", "second")


def test_provider_error_details_do_not_echo_key_or_document():
    import openai

    from app.platform.llm.providers.openai import _error_for

    req = httpx.Request("POST", "https://example.test")
    error = openai.BadRequestError(
        "private-contract-and-key",
        response=httpx.Response(400, request=req),
        body={"message": "private-contract-and-key"},
    )
    assert "private-contract-and-key" not in str(_error_for(error).detail)
