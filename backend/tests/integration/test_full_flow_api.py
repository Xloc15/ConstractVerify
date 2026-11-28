"""Luồng đầy đủ qua HTTP với EXTRACTION_MODE=fixture, LLM_PROVIDER=fake (không cần API key)."""

import json
from dataclasses import replace
from datetime import timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.config import settings
from app.main import create_app

CASES = Path(__file__).parents[1] / "fixtures/cases"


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


def scan(client, case_id, lender):
    sid = client.post("/api/sessions").json()["session_id"]
    image = (CASES / case_id / "images/sample.png").read_bytes()
    r = client.post(
        f"/api/sessions/{sid}/pages",
        files=[("files", ("hop-dong.png", image, "image/png"))],
        data={"order": "[0]"},
    )
    assert r.status_code == 200, r.text
    r = client.post(f"/api/sessions/{sid}/extraction", json={"lender_kind": lender})
    assert r.status_code == 200, r.text
    return sid, r.json()


def edits_for(case_id):
    return json.loads((CASES / case_id / "confirm_edits.json").read_text(encoding="utf-8"))


def test_scan_confirm_report_case02(client):
    sid, snap = scan(client, "case02_deduction", "individual")
    assert snap["status"] == "ready" and snap["extraction"]["extraction_id"] == "case02_deduction"
    assert snap["page_urls"] == [f"/api/sessions/{sid}/pages/1/image"]
    assert client.get(snap["page_urls"][0]).headers["content-type"] == "image/jpeg"

    assert client.get(f"/api/sessions/{sid}/report").json()["detail"]["code"] == "REPORT_NOT_READY"

    edits = edits_for("case02_deduction")
    without_ack = {**edits, "confirmed_derived": []}
    r = client.post(f"/api/sessions/{sid}/confirm", json=without_ack)
    assert r.status_code == 422 and r.json()["detail"]["code"] == "CONFIRM_DERIVED_REQUIRED"

    r = client.post(f"/api/sessions/{sid}/confirm", json=edits)
    assert r.status_code == 200 and r.json()["status"] == "confirmed"
    confirmed = r.json()["confirmed"]

    report = client.get(f"/api/sessions/{sid}/report").json()
    assert report["verdict"] == "high_risk"
    assert report["input_hash"] == confirmed["hash"]
    assert report["numbers"]["legal_rate"] == "1.140625"
    assert report["numbers"]["amount_received"] == 8_000_000
    assert report["numbers"]["show_multiple"] is True  # gấp ~5,7 lần (Design.md D15)
    assert report["branch_status"] == {"rule_engine": "ok", "clause_analysis": "ok"}
    t02 = next(f for f in report["findings"] if f["quote"])
    assert t02["quote"]["text"] == "Phí hồ sơ 2.000.000đ trừ ngay khi giải ngân"
    assert client.get(f"/api/sessions/{sid}").json()["report_ready"] is True

    # Sửa lại với version cũ → xung đột (hai tab).
    r = client.post(f"/api/sessions/{sid}/confirm", json=edits)
    assert r.status_code == 409 and r.json()["detail"]["code"] == "CONFIRM_VERSION_CONFLICT"
    r = client.post(f"/api/sessions/{sid}/confirm", json={**edits, "based_on_version": 1})
    assert r.json()["confirmed"]["version"] == 2

    assert client.post(f"/api/sessions/{sid}/report/retry").json()["verdict"] == "high_risk"


def test_out_of_scope_report_without_confirm(client):
    sid, snap = scan(client, "case05_outside", "credit_institution")
    assert snap["status"] == "out_of_scope"
    report = client.get(f"/api/sessions/{sid}/report").json()
    assert report["verdict_reason_code"] == "OUT_OF_SCOPE_CREDIT_INSTITUTION"
    assert report["numbers"] is None and report["breakdown"] is None
    assert report["branch_status"] == {"rule_engine": "skipped", "clause_analysis": "skipped"}


def test_reclassify_on_confirm(client):
    sid, _ = scan(client, "case01_clean", "individual")
    edits = {**edits_for("case01_clean"), "lender_kind": "credit_institution"}
    r = client.post(f"/api/sessions/{sid}/confirm", json=edits)
    assert r.json()["status"] == "out_of_scope"


def test_unknown_image_in_fixture_mode(client):
    sid = client.post("/api/sessions").json()["session_id"]
    from io import BytesIO

    from PIL import Image

    buf = BytesIO()
    Image.new("RGB", (900, 1200), "white").save(buf, "PNG")
    # ảnh trắng có thể bị coi là quá mờ ở ingest; cả hai đều không phải 200
    r = client.post(
        f"/api/sessions/{sid}/pages",
        files=[("files", ("x.png", buf.getvalue(), "image/png"))],
        data={"order": "[0]"},
    )
    if r.status_code == 200:
        r = client.post(f"/api/sessions/{sid}/extraction", json={"lender_kind": "individual"})
        assert r.json()["detail"]["code"] == "EXTRACTION_FIXTURE_NOT_FOUND"
    else:
        assert r.json()["detail"]["code"].startswith("INGEST_")


def test_delete_and_expiry(client):
    sid = client.post("/api/sessions").json()["session_id"]
    assert client.delete(f"/api/sessions/{sid}").status_code == 204
    assert client.get(f"/api/sessions/{sid}").json()["detail"]["code"] == "SESSION_NOT_FOUND"

    store = client.app.state.pipeline.store
    sid = client.post("/api/sessions").json()["session_id"]
    directory = store.get(sid).directory
    store.get(sid).expires_at -= timedelta(hours=1)
    r = client.get(f"/api/sessions/{sid}")
    assert r.status_code == 410 and r.json()["detail"]["code"] == "SESSION_EXPIRED"
    assert not directory.exists()


def test_dev_endpoints(client):
    cases = client.get("/api/dev/cases").json()
    assert {"case01_clean", "case10_app_daily_fraud"} <= {c["case_id"] for c in cases}
    r = client.post("/api/dev/analyze", json={"case_id": "case03_daily"}).json()
    assert r["mismatches"] == [] and r["report"]["verdict"] == "caution"
    cfg = client.get("/api/config").json()
    assert cfg["session_ttl_min"] == settings.session_ttl_min and cfg["dev_endpoints"] is True


def test_dev_endpoints_hidden_outside_dev(tmp_path):
    config = replace(settings, app_env="prod", session_dir=tmp_path / "s")
    with TestClient(create_app(config)) as c:
        assert c.get("/api/dev/cases").status_code == 404
