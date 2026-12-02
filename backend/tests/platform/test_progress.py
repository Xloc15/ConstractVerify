"""Tiến độ đọc hợp đồng cho khung "hệ thống đang làm gì" (giảm độ trễ cảm nhận)."""

from dataclasses import replace
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.config import settings
from app.contracts.errors import AppError
from app.main import create_app
from app.platform.llm.budget import llm_step, progress_sink
from app.platform.llm.fallback import FallbackLLM

CASES = Path(__file__).parents[1] / "fixtures/cases"


class _Flaky:
    def __init__(self, label, fails):
        self.label, self.fails, self.calls = label, fails, 0

    def complete(self, **_):
        self.calls += 1
        if self.calls <= self.fails:
            raise AppError("LLM_API_ERROR", "overloaded", {"status_code": 503})
        return {"ok": True}


def test_chain_reports_start_wait_and_result_without_content():
    seen = []
    chain = FallbackLLM([_Flaky("gemini:a", 1)], sleep=lambda _: None)
    with progress_sink(lambda code, info: seen.append((code, info))), llm_step("extract"):
        chain.complete(prompt="BÍ MẬT HỢP ĐỒNG", response_model=None)
    codes = [code for code, _ in seen]
    assert codes == ["llm_start", "llm_result", "llm_wait", "llm_start", "llm_result"]
    assert seen[1][1]["outcome"] == "LLM_API_ERROR"
    assert seen[-1][1]["outcome"] == "accepted"
    assert all(info.get("step") == "extract" for _, info in seen)
    assert "BÍ MẬT" not in repr(seen)


def test_broken_sink_never_breaks_the_call():
    def sink(code, info):
        raise RuntimeError("ui down")

    chain = FallbackLLM([_Flaky("a", 0)])
    with progress_sink(sink):
        assert chain.complete(prompt="p", response_model=None) == {"ok": True}


@pytest.fixture
def client(tmp_path):
    config = replace(
        settings,
        app_env="dev",
        llm_provider="fake",
        extraction_mode="fixture",
        demo_mode=False,
        session_dir=tmp_path / "sessions",
        clause_timeout_s=10,
    )
    with TestClient(create_app(config)) as c:
        yield c


def test_progress_endpoint_reports_finished_extraction(client):
    sid = client.post("/api/sessions").json()["session_id"]
    image = (CASES / "case01_clean/images/sample.png").read_bytes()
    client.post(
        f"/api/sessions/{sid}/pages",
        files=[("files", ("hop-dong.png", image, "image/png"))],
        data={"order": "[0]"},
    )
    assert client.get(f"/api/sessions/{sid}/progress").json()["events"] == []
    assert (
        client.post(
            f"/api/sessions/{sid}/extraction", json={"lender_kind": "individual"}
        ).status_code
        == 200
    )
    body = client.get(f"/api/sessions/{sid}/progress").json()
    assert body["status"] == "ready"
    assert [e["code"] for e in body["events"]] == ["classify", "done"]
    assert body["server_time"]


def test_progress_unknown_session_is_404(client):
    assert client.get("/api/sessions/khong-co/progress").status_code == 404
