"""Tài khoản, quyền sở hữu phiên và lịch sử (ADR 0004 bước 2–5), qua HTTP.

EXTRACTION_MODE=fixture, LLM_PROVIDER=fake, CSDL SQLite trong bộ nhớ (conftest).
"""

import json
import re
from dataclasses import replace
from datetime import timedelta
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.config import settings
from app.contracts.errors import AppError
from app.main import create_app
from app.platform.auth.google import GoogleOAuth

CASES = Path(__file__).parents[1] / "fixtures/cases"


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
        yield application


def login(app, name="Lan"):
    client = TestClient(app)
    r = client.post("/api/auth/dev-login", json={"name": name})
    assert r.status_code == 200, r.text
    assert r.json()["user"]["display_name"] == name
    return client


def confirmed_session(client, case="case02_deduction"):
    sid = client.post("/api/sessions").json()["session_id"]
    image = (CASES / case / "images/sample.png").read_bytes()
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
    body = json.loads((CASES / case / "confirm_edits.json").read_text(encoding="utf-8"))
    body["confirmed_fields"] = [
        f"fields.{n}"
        for n in (
            "principal_stated",
            "amount_received",
            "disbursement_date",
            "interest",
            "repayment",
        )
    ] + [f"money_items[{m['id']}]" for m in body.get("money_item_decisions", [])]
    assert client.post(f"/api/sessions/{sid}/confirm", json=body).status_code == 200
    return sid


def test_guest_state_and_dev_login_off_by_default(tmp_path):
    config = replace(settings, app_env="dev", llm_provider="fake", session_dir=tmp_path)
    with TestClient(create_app(config)) as client:
        state = client.get("/api/auth/me").json()
        assert state["user"] is None and state["dev_login_enabled"] is False
        assert state["retention_days"] == 90
        assert client.post("/api/auth/dev-login", json={}).status_code == 404
        assert client.get("/api/history").json()["detail"]["code"] == "AUTH_REQUIRED"


def test_session_of_logged_in_user_is_private(app):
    owner = login(app, "Lan")
    sid = owner.post("/api/sessions").json()["session_id"]
    assert owner.get(f"/api/sessions/{sid}").status_code == 200
    guest = TestClient(app)
    assert guest.get(f"/api/sessions/{sid}").json()["detail"]["code"] == "SESSION_NOT_FOUND"
    other = login(app, "Minh")
    assert other.get(f"/api/sessions/{sid}/progress").status_code == 404
    # Phiên khách vẫn mở bằng capability URL như trước.
    open_sid = guest.post("/api/sessions").json()["session_id"]
    assert other.get(f"/api/sessions/{open_sid}").status_code == 200


def test_save_list_view_chat_delete(app):
    client = login(app)
    sid = confirmed_session(client)
    r = client.post("/api/history", json={"session_id": sid, "consent": False})
    assert r.json()["detail"]["code"] == "HISTORY_CONSENT_REQUIRED"
    item = client.post("/api/history", json={"session_id": sid, "consent": True})
    assert item.status_code == 201, item.text
    item = item.json()
    assert item["title"].startswith("Hợp đồng vay 10.000.000 đ")
    # Lưu lại cùng báo cáo → không tạo bản trùng.
    again = client.post("/api/history", json={"session_id": sid, "consent": True}).json()
    assert again["id"] == item["id"]
    listing = client.get("/api/history").json()
    assert [i["id"] for i in listing["items"]] == [item["id"]]

    detail = client.get(f"/api/history/{item['id']}").json()
    assert detail["report"]["input_hash"] and detail["chat"]["turns"] == []
    left = detail["chat"]["questions_left"]
    answer = client.post(f"/api/history/{item['id']}/chat", json={"message": "Phí là gì?"})
    assert answer.status_code == 200, answer.text
    assert answer.json()["questions_left"] == left - 1
    turns = client.get(f"/api/history/{item['id']}/chat").json()["turns"]
    assert [t["role"] for t in turns] == ["user", "assistant"]
    assert turns[0]["content"] == "Phí là gì?"

    # Người khác không đọc, không chat, không xóa được.
    other = login(app, "Minh")
    for call in (
        lambda: other.get(f"/api/history/{item['id']}"),
        lambda: other.post(f"/api/history/{item['id']}/chat", json={"message": "x"}),
        lambda: other.delete(f"/api/history/{item['id']}"),
    ):
        assert call().json()["detail"]["code"] == "HISTORY_NOT_FOUND"
    assert other.get("/api/history").json()["items"] == []

    assert client.delete(f"/api/history/{item['id']}").status_code == 204
    assert client.get(f"/api/history/{item['id']}").status_code == 404
    with app.state.db.engine.connect() as conn:
        assert conn.execute(text("select count(*) from chat_messages")).scalar() == 0
        kinds = [r[0] for r in conn.execute(text("select kind from audit_events"))]
    assert {"save", "delete"} <= set(kinds)


def test_guest_session_is_claimed_on_save_and_then_private(app):
    guest = TestClient(app)
    sid = confirmed_session(guest)
    user = login(app)
    user.post("/api/history", json={"session_id": sid, "consent": True})
    assert guest.get(f"/api/sessions/{sid}").status_code == 404
    other = login(app, "Minh")
    r = other.post("/api/history", json={"session_id": sid, "consent": True})
    assert r.json()["detail"]["code"] == "SESSION_NOT_FOUND"


def test_history_is_encrypted_and_pii_masked(app):
    client = login(app)
    sid = confirmed_session(client)
    item = client.post("/api/history", json={"session_id": sid, "consent": True}).json()
    headline = client.get(f"/api/history/{item['id']}").json()["report"]["headline"]
    with app.state.db.engine.connect() as conn:
        row = conn.execute(text("select report_enc, clauses_enc from analyses")).one()
    assert headline not in row[0] and "input_hash" not in row[0]
    _, _, _, clauses = app.state.db.get_analysis(
        client.get("/api/auth/me").json()["user"]["id"], item["id"]
    )
    patterns = app.state.pipeline.kb.intake.pii_patterns

    for clause in clauses:
        for pattern in patterns.values():
            assert not re.search(pattern, clause["text"], flags=re.IGNORECASE)


def test_expired_history_is_hidden_then_purged(app):
    client = login(app)
    sid = confirmed_session(client)
    item = client.post("/api/history", json={"session_id": sid, "consent": True}).json()
    user_id = client.get("/api/auth/me").json()["user"]["id"]
    db = app.state.db
    real = db.clock
    # Sau 91 ngày: bản ghi (90 ngày) đã hết hạn; phiên đăng nhập (30 ngày) cũng hết.
    db.clock = lambda: real() + timedelta(days=91)
    try:
        assert db.list_analyses(user_id) == []
        with pytest.raises(AppError, match="HISTORY_NOT_FOUND"):
            db.get_analysis(user_id, item["id"])
        assert client.get("/api/auth/me").json()["user"] is None
        assert db.purge_expired() == 1
    finally:
        db.clock = real
    assert db.list_analyses(user_id) == []  # đã xóa cứng, kể cả khi quay lại đồng hồ thật


def test_logout_and_delete_account(app):
    client = login(app)
    sid = confirmed_session(client)
    client.post("/api/history", json={"session_id": sid, "consent": True})
    assert client.delete("/api/auth/me").status_code == 204
    assert client.get("/api/auth/me").json()["user"] is None
    with app.state.db.engine.connect() as conn:
        assert conn.execute(text("select count(*) from analyses")).scalar() == 0
        assert conn.execute(text("select count(*) from users")).scalar() == 0
    second = login(app, "Hoa")
    assert second.post("/api/auth/logout").status_code == 204
    assert second.get("/api/auth/me").json()["user"] is None


def _google(app, handler):
    app.state.google = GoogleOAuth(
        "cid",
        "secret",
        "http://testserver/api/auth/google/callback",
        http=httpx.Client(transport=httpx.MockTransport(handler)),
    )


def test_google_login_flow_and_state_check(app):
    def handler(request: httpx.Request):
        if request.url.path == "/token":
            assert b"code=abc" in request.content
            return httpx.Response(200, json={"access_token": "at"})
        assert request.headers["Authorization"] == "Bearer at"
        return httpx.Response(
            200,
            json={"sub": "g-1", "email": "A@x.com", "email_verified": True, "given_name": "An"},
        )

    _google(app, handler)
    client = TestClient(app, follow_redirects=False)
    start = client.get("/api/auth/google/start", params={"return_to": "//evil.example"})
    assert start.status_code == 302 and start.headers["location"].startswith(
        "https://accounts.google.com/"
    )
    state = start.headers["location"].split("state=")[1].split("&")[0]
    bad = client.get("/api/auth/google/callback", params={"code": "abc", "state": "x"})
    assert "auth_error=state" in bad.headers["location"]
    start = client.get("/api/auth/google/start", params={"return_to": "//evil.example"})
    state = start.headers["location"].split("state=")[1].split("&")[0]
    ok = client.get("/api/auth/google/callback", params={"code": "abc", "state": state})
    assert ok.status_code == 302 and ok.headers["location"] == "/history"  # không open redirect
    me = client.get("/api/auth/me").json()["user"]
    assert me["display_name"] == "An" and me["provider"] == "google"
    with app.state.db.engine.connect() as conn:
        stored = conn.execute(text("select email_hash from users where provider='google'")).one()
    assert "@" not in stored[0]


def test_google_not_configured(app):
    app.state.google = None
    client = TestClient(app, follow_redirects=False)
    r = client.get("/api/auth/google/start")
    assert r.json()["detail"]["code"] == "AUTH_NOT_CONFIGURED"
