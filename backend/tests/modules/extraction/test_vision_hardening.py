import json
import threading
from concurrent.futures import ThreadPoolExecutor

import httpx
import pytest
from pydantic import BaseModel
from test_compact import transport
from test_vision_pages import Client, setup

from app.contracts.errors import AppError
from app.modules.extraction.config import ExtractionConfig
from app.modules.extraction.service import run
from app.modules.extraction.vision_reader import read_pages
from app.platform.llm.budget import Budget, scope, timeout_seconds
from app.platform.llm.fallback import FallbackLLM
from app.platform.llm.providers.gemini import GeminiClient
from app.platform.storage.reading_cache import ReadingCache
from app.platform.storage.sessions import SessionStore


def test_late_valid_result_is_kept():
    budget = Budget(2, 300)
    budget.deadline = 0
    budget.finish()
    with pytest.raises(AppError):
        budget.consume()


def test_atomic_budget():
    budget = Budget(2, 300)

    def attempt(_):
        try:
            budget.consume()
            return True
        except AppError:
            return False

    with ThreadPoolExecutor(8) as pool:
        assert sum(pool.map(attempt, range(30))) == 2


def test_timeout_is_limited_to_remaining_deadline():
    with scope(2, 1):
        assert 0 < timeout_seconds(240) <= 1


def test_gemini_schema_fallback_counts_second_http_and_usage():
    class Output(BaseModel):
        value: int

    calls = []

    def respond(req):
        calls.append(req)
        if len(calls) == 1:
            return httpx.Response(400, json={"error": {"message": "schema has too many states"}})
        return httpx.Response(
            200,
            json={
                "usageMetadata": {"promptTokenCount": 12, "candidatesTokenCount": 3},
                "candidates": [
                    {
                        "finishReason": "STOP",
                        "content": {"parts": [{"text": json.dumps({"value": 1})}]},
                    }
                ],
            },
        )

    with httpx.Client(transport=httpx.MockTransport(respond)) as http:
        client = GeminiClient(api_key="test", model="mock", client=http, max_retries=0)
        client.label = "gemini:mock"
        with scope(1, 300):
            with pytest.raises(AppError, match="VISION_BUDGET_EXHAUSTED"):
                FallbackLLM([client]).complete(prompt="test", response_model=Output)
        assert len(calls) == 1
        calls.clear()
        with scope(2, 300) as budget:
            assert FallbackLLM([client]).complete(prompt="test", response_model=Output).value == 1
            assert budget.remaining == 0
            assert budget.events[0]["prompt_tokens"] == 12
        assert len(calls) == 2


def test_parallel_pages_preserve_order_and_isolate_attempts(tmp_path):
    data, _ = transport()
    data["clauses"] = [
        {"page": n, "kind": "article", "text": f"Điều {n}. Không thu phí."} for n in range(1, 4)
    ]
    pages, chain, client = setup(data, tmp_path)
    barrier = threading.Barrier(2)
    original = client.complete

    def complete(**kwargs):
        n = int(__import__("pathlib").Path(kwargs["images"][0]).stem[1:])
        if n < 3:
            barrier.wait(timeout=5)
        return original(**kwargs)

    client.complete = complete
    with scope(4, 300):
        result = read_pages(pages, chain, concurrency=2)
    assert [p.page for p in result.readings] == [1, 2, 3]
    assert all(
        len(p.reader_metrics) == 1 and p.reader_metrics[0]["outcome"] == "accepted"
        for p in result.readings
    )


def test_retry_only_reads_failed_pages_and_session_cache_closes(tmp_path):
    data, _ = transport()
    data["clauses"] = [
        {"page": n, "kind": "article", "text": f"Điều {n}. Không thu phí."} for n in range(1, 3)
    ]
    pages, chain, client = setup(data, tmp_path)
    cache = ReadingCache()
    original = client.complete
    fail = [True]
    calls = []

    def complete(**kwargs):
        n = int(__import__("pathlib").Path(kwargs["images"][0]).stem[1:])
        calls.append(n)
        if n == 2 and fail[0]:
            raise AppError("VISION_TIMEOUT", "timeout")
        return original(**kwargs)

    client.complete = complete
    with pytest.raises(AppError):
        read_pages(pages, chain, concurrency=1, cache=cache)
    fail[0] = False
    read_pages(pages, chain, concurrency=1, cache=cache)
    assert calls == [1, 2, 2]
    read_pages(pages, chain, cache=ReadingCache())
    assert calls[-2:] == [1, 2]
    store = SessionStore(tmp_path / "sessions", 30)
    session = store.create()
    session.reading_cache = cache
    store.delete(session.id)
    assert cache.closed and not cache.entries


def test_facts_uses_text_client_and_masks_pii_without_losing_money(tmp_path, kb):
    data, _ = transport()
    data["clauses"][0]["text"] += " CCCD: 012345678901. SĐT: 0912345678. STK: 12345678901234."
    pages, chain, vision = setup(data, tmp_path)

    class Facts(Client):
        model = "text-model"

        def complete(self, **kwargs):
            assert not kwargs["images"]
            for private in ["012345678901", "0912345678", "12345678901234"]:
                assert private not in kwargs["prompt"]
            assert "10.000.000" in kwargs["prompt"] or "10000000" in kwargs["prompt"]
            return super().complete(**kwargs)

    facts = Facts(data)
    result = run(
        pages, chain, kb, config=ExtractionConfig(transport="vision_pages"), facts_llm=facts
    )
    assert result.fields.principal_stated.value == 10000000
    assert len(facts.calls) == 1 and len(vision.calls) == len(pages.pages)


def test_failed_page_stops_pages_not_yet_started(tmp_path):
    """2.2: trang lỗi → các trang còn chờ không gọi provider nữa."""
    data, _ = transport()
    data["clauses"] = [
        {"page": n, "kind": "article", "text": f"Điều {n}. Không thu phí."} for n in range(1, 6)
    ]
    pages, chain, client = setup(data, tmp_path)
    calls = []
    original = client.complete

    def complete(**kwargs):
        n = int(__import__("pathlib").Path(kwargs["images"][0]).stem[1:])
        calls.append(n)
        if n == 1:
            raise AppError("VISION_TIMEOUT", "timeout")
        return original(**kwargs)

    client.complete = complete
    with pytest.raises(AppError) as error:
        read_pages(pages, chain, concurrency=1)
    assert error.value.code == "VISION_TIMEOUT"
    assert calls == [1]
