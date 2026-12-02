"""Hợp đồng thuê nhà ở qua HTTP (ADR 0005): đọc → xác nhận → báo cáo → chatbot → lịch sử.

LLM giả (không cần API key): một FakeLLM trả lời cả bước đọc trang, trích dữ kiện, rà soát và chat.
"""

from dataclasses import replace
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.config import settings
from app.main import create_app
from app.platform.llm.fake import FakeLLM

CASES = Path(__file__).parents[1] / "fixtures/cases"
PAGE = (
    "HỢP ĐỒNG THUÊ NHÀ Ở\n"
    "Bên cho thuê: Bên A. Bên thuê: Bên B.\n"
    "Giá thuê là 4.000.000 đồng/tháng.\n"
    "Bên thuê đặt cọc 16.000.000 đồng.\n"
    "Thời hạn thuê 12 tháng.\n"
    "Bên cho thuê được tăng giá thuê bất cứ lúc nào."
)


def fake_llm():
    line = lambda path, value, n: {  # noqa: E731
        "path": path, "value": value, "clause": 1, "line_start": n, "line_end": n,
        "status": "found",
    }  # fmt: skip
    return FakeLLM(
        {
            "VisionPage": {"readable": True, "blocks": [{"text": PAGE, "uncertain": False}]},
            "RentalRawFacts": {
                "fields": [
                    line("monthly_rent", "4000000", 3),
                    line("deposit", "16000000", 4),
                    line("term_months", "12", 5),
                ]
            },
            "RentalRawReview": {
                "hits": [{"trap_code": "TR02", "clause": 1, "line_start": 6, "line_end": 6}],
                "reviewed_clauses": [1],
            },
            "ChatRawAnswer": {"answer": "Tiền cọc gấp 4 lần tiền thuê một tháng."},
        },
        model="fake-rental",
    )


@pytest.fixture
def app(tmp_path):
    config = replace(
        settings,
        app_env="dev",
        auth_dev_login=True,
        llm_provider="fake",
        extraction_mode="fixture",
        demo_mode=False,
        session_dir=tmp_path / "sessions",
        clause_timeout_s=10,
    )
    application = create_app(config)
    with TestClient(application):
        llm = fake_llm()
        pipeline = application.state.pipeline
        pipeline.vision_llm = pipeline.clause_llm = pipeline.chat_llm = llm
        yield application


def read_rental(client):
    sid = client.post("/api/sessions").json()["session_id"]
    image = (CASES / "case01_clean/images/sample.png").read_bytes()
    client.post(
        f"/api/sessions/{sid}/pages",
        files=[("files", ("thue-nha.png", image, "image/png"))],
        data={"order": "[0]"},
    )
    r = client.post(
        f"/api/sessions/{sid}/extraction",
        json={"lender_kind": "unknown", "contract_type": "rental_housing"},
    )
    assert r.status_code == 200, r.text
    assert r.json()["contract_type"] == "rental_housing" and r.json()["status"] == "ready"
    return sid


def test_rental_flow_end_to_end(app):
    client = TestClient(app)
    sid = read_rental(client)
    snap = client.get(f"/api/sessions/{sid}/rental").json()
    assert snap["extraction"]["fields"]["deposit"]["value"] == 16_000_000
    assert snap["extraction"]["fields"]["deposit"]["evidence"]["quote"] == (
        "Bên thuê đặt cọc 16.000.000 đồng."
    )
    assert client.get(f"/api/sessions/{sid}/report").json()["detail"]["code"] == "REPORT_NOT_READY"
    r = client.post(f"/api/sessions/{sid}/rental/confirm", json={"values": {}, "reviewed": False})
    assert r.json()["detail"]["code"] == "CONFIRM_REVIEW_REQUIRED"
    r = client.post(f"/api/sessions/{sid}/rental/confirm", json={"values": {}, "reviewed": True})
    assert r.status_code == 200 and r.json()["status"] == "confirmed"

    report = client.get(f"/api/sessions/{sid}/report").json()
    assert report["contract_type"] == "rental_housing" and report["verdict"] == "caution"
    assert report["numbers"] is None and report["rental"]["deposit_months"] == "4.0"
    assert {f["trap_code"] or f["rule_id"] for f in report["findings"]} >= {
        "TR02",
        "RR01_DEPOSIT_MONTHS",
    }
    snapshot = client.get(f"/api/sessions/{sid}/extraction").json()
    assert snapshot["contract_type"] == "rental_housing"
    assert snapshot["confirmed_hash"] == report["input_hash"]

    guest = client.post(f"/api/sessions/{sid}/chat", json={"message": "Cọc bao nhiêu?"})
    assert guest.status_code == 401 and guest.json()["detail"]["code"] == "AUTH_REQUIRED"
    assert client.post("/api/auth/dev-login", json={"name": "Lan"}).status_code == 200
    answer = client.post(f"/api/sessions/{sid}/chat", json={"message": "Cọc bao nhiêu?"})
    assert answer.status_code == 200, answer.text
    assert answer.json()["outcome"] == "answered"


def test_rental_report_can_be_saved_and_chatted_from_history(app):
    client = TestClient(app)
    assert client.post("/api/auth/dev-login", json={"name": "Lan"}).status_code == 200
    sid = read_rental(client)
    client.post(f"/api/sessions/{sid}/rental/confirm", json={"values": {}, "reviewed": True})
    item = client.post("/api/history", json={"session_id": sid, "consent": True})
    assert item.status_code == 201, item.text
    assert item.json()["title"] == "Hợp đồng thuê nhà 4.000.000 đ/tháng · Cần cân nhắc"
    detail = client.get(f"/api/history/{item.json()['id']}").json()
    assert detail["report"]["contract_type"] == "rental_housing"
    r = client.post(f"/api/history/{item.json()['id']}/chat", json={"message": "Cọc?"})
    assert r.status_code == 200, r.text


def test_rental_endpoints_reject_loan_sessions(app):
    client = TestClient(app)
    sid = client.post("/api/sessions").json()["session_id"]
    image = (CASES / "case01_clean/images/sample.png").read_bytes()
    client.post(
        f"/api/sessions/{sid}/pages",
        files=[("files", ("hd.png", image, "image/png"))],
        data={"order": "[0]"},
    )
    assert (
        client.post(
            f"/api/sessions/{sid}/extraction", json={"lender_kind": "individual"}
        ).status_code
        == 200
    )
    assert client.get(f"/api/sessions/{sid}/rental").json()["detail"]["code"] == (
        "CONTRACT_TYPE_MISMATCH"
    )
    bad = client.post(
        f"/api/sessions/{sid}/extraction",
        json={"lender_kind": "individual", "contract_type": "deposit_sale"},
    )
    assert bad.status_code == 422
