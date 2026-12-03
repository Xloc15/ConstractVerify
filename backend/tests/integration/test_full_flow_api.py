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
        auth_dev_login=True,
        llm_provider="fake",
        extraction_mode="fixture",
        demo_mode=False,
        session_dir=tmp_path / "sessions",
        clause_timeout_s=10,
    )
    with TestClient(create_app(config)) as c:
        yield c


def login(client, name="Lan"):
    """Chatbot chỉ dành cho người đã đăng nhập."""
    assert client.post("/api/auth/dev-login", json={"name": name}).status_code == 200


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
    body = json.loads((CASES / case_id / "confirm_edits.json").read_text(encoding="utf-8"))
    body["confirmed_fields"] = [
        f"fields.{n}"
        for n in (
            "principal_stated",
            "amount_received",
            "disbursement_date",
            "interest",
            "repayment",
        )
    ]
    body["confirmed_fields"] += [
        f"money_items[{m['id']}]" for m in body.get("money_item_decisions", [])
    ]
    return body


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


def test_http_cannot_bypass_review_and_preview_does_not_save(client):
    sid, _ = scan(client, "case01_clean", "individual")
    body = edits_for("case01_clean")
    body["confirmed_fields"] = []
    body["review_required"] = False
    view = client.post(f"/api/sessions/{sid}/confirm/review", json=body)
    assert view.status_code == 200
    assert view.json()["pending_count"] == 5
    assert client.get(f"/api/sessions/{sid}").json()["has_confirmed"] is False
    response = client.post(f"/api/sessions/{sid}/confirm", json=body)
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "CONFIRM_REVIEW_REQUIRED"
    body["confirmed_fields"] = view.json()["pending"]
    assert client.post(f"/api/sessions/{sid}/confirm", json=body).status_code == 200


def test_http_upload_accepts_ten_files_but_rejects_eleven(client):
    config = client.get("/api/config").json()
    assert config["max_pages"] == 10
    assert config["max_upload_mb"] == 30
    sid = client.post("/api/sessions").json()["session_id"]
    image = (CASES / "case01_clean/images/sample.png").read_bytes()
    files = [("files", (f"page{i}.png", image, "image/png")) for i in range(10)]
    response = client.post(
        f"/api/sessions/{sid}/pages", files=files, data={"order": json.dumps(list(range(10)))}
    )
    assert response.status_code == 200
    assert len(response.json()["page_urls"]) == 10
    response = client.post(
        f"/api/sessions/{sid}/pages",
        files=files + [files[0]],
        data={"order": json.dumps(list(range(11)))},
    )
    assert response.status_code == 422


def test_real_provider_503_then_manual_retry_preserves_upload(client):
    from unittest.mock import patch

    import httpx

    from app.platform.llm.providers.gemini import GeminiClient

    pipeline = client.app.state.pipeline
    pipeline.extraction_mode = "real"
    raw = json.loads((CASES / "case01_clean/vision.json").read_text(encoding="utf-8"))
    calls = []

    def handle(request):
        calls.append(request)
        if len(calls) <= 2:
            return httpx.Response(503)
        return httpx.Response(
            200,
            json={
                "candidates": [
                    {"finishReason": "STOP", "content": {"parts": [{"text": json.dumps(raw)}]}}
                ]
            },
        )

    with (
        httpx.Client(transport=httpx.MockTransport(handle)) as http,
        patch("app.platform.llm.providers.gemini.time.sleep"),
    ):
        from app.modules.extraction.config import ExtractionConfig

        pipeline.extraction_config = ExtractionConfig(transport="legacy")
        pipeline.vision_llm = GeminiClient(api_key="test", model="test", client=http)
        pipeline.vision_llm.compact_extraction = False
        sid = client.post("/api/sessions").json()["session_id"]
        image = (CASES / "case01_clean/images/sample.png").read_bytes()
        upload = client.post(
            f"/api/sessions/{sid}/pages",
            files=[("files", ("x.png", image, "image/png"))],
            data={"order": "[0]"},
        )
        assert upload.status_code == 200
        path = f"/api/sessions/{sid}/extraction"
        fail = client.post(path, json={"lender_kind": "unknown"})
        assert fail.status_code == 503
        assert fail.json()["detail"]["detail"]["http_status"] == 503
        assert client.get(path).json()["status"] == "failed"
        assert client.get(upload.json()["page_urls"][0]).status_code == 200
        retry = client.post(path, json={"lender_kind": "unknown"})
        assert retry.status_code == 200
        snap = retry.json()
        assert snap["extraction"]["fields"]["amount_received"]["value"] == 10_000_000
        edits = edits_for("case01_clean")
        edits["extraction_id"] = snap["extraction"]["extraction_id"]
        assert client.post(f"/api/sessions/{sid}/confirm/review", json=edits).status_code == 200
        assert client.post(f"/api/sessions/{sid}/confirm", json=edits).status_code == 200
        assert client.get(f"/api/sessions/{sid}/report").status_code == 200
    assert len(calls) == 3


def test_duplicate_extraction_is_rejected_without_second_model_call(client):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Event

    from app.modules.extraction.raw_schema import VisionExtraction

    pipeline = client.app.state.pipeline
    entered, release = Event(), Event()

    class BlockingClient:
        model = "blocking-test"
        calls = 0

        def complete(self, **kwargs):
            self.calls += 1
            entered.set()
            assert release.wait(5)
            return VisionExtraction.model_validate_json(
                (CASES / "case01_clean/vision.json").read_text(encoding="utf-8")
            )

    sid, _ = scan(client, "case01_clean", "individual")
    pipeline.extraction_mode = "real"
    from app.modules.extraction.config import ExtractionConfig

    pipeline.extraction_config = ExtractionConfig(transport="legacy")
    pipeline.vision_llm = BlockingClient()
    path = f"/api/sessions/{sid}/extraction"
    with ThreadPoolExecutor(1) as executor:
        pending = executor.submit(client.post, path, json={"lender_kind": "individual"})
        try:
            assert entered.wait(5)
            response = client.post(path, json={"lender_kind": "individual"})
            assert response.status_code == 409
            assert response.json()["detail"]["code"] == "EXTRACTION_IN_PROGRESS"
        finally:
            release.set()
        assert pending.result(timeout=5).status_code == 200
    assert pipeline.vision_llm.calls == 1


def test_unexpected_provider_error_does_not_leave_session_busy(client):
    sid, _ = scan(client, "case01_clean", "individual")
    pipeline = client.app.state.pipeline

    class BrokenClient:
        model = "test"

        def complete(self, **kwargs):
            raise KeyError("sensitive-input")

    pipeline.extraction_mode, pipeline.vision_llm = "real", BrokenClient()
    path = f"/api/sessions/{sid}/extraction"
    response = client.post(path, json={"lender_kind": "individual"})
    assert response.status_code == 500 and "sensitive-input" not in response.text
    assert client.get(path).json()["status"] == "failed"


def test_session_timings_cover_each_step(client):
    """A2: mỗi bước của pipeline ghi thời gian vào phiên; không có nội dung hợp đồng."""
    sid, _ = scan(client, "case02_deduction", "individual")
    assert client.post(
        f"/api/sessions/{sid}/confirm", json=edits_for("case02_deduction")
    ).is_success
    assert client.get(f"/api/sessions/{sid}/report").is_success

    body = client.get(f"/api/sessions/{sid}/timings").json()
    steps = [s["step"] for s in body["steps"]]
    for step in (
        "ingest",
        "extraction",
        "classify",
        "confirm",
        "clause_analysis",
        "clause_wait",
        "rule_engine",
        "aggregate",
        "explain",
        "output_guard",
        "report",
    ):
        assert step in steps, step
    assert all(s["ok"] and s["duration_ms"] >= 0 for s in body["steps"])
    assert set(body["steps"][0]) == {
        "step",
        "started_at",
        "duration_ms",
        "ok",
        "error_code",
        "generation",
    }


def test_failed_step_records_error_code(client):
    sid, _ = scan(client, "case02_deduction", "individual")
    bad = {**edits_for("case02_deduction"), "confirmed_derived": []}
    assert client.post(f"/api/sessions/{sid}/confirm", json=bad).status_code == 422
    confirm = [
        s
        for s in client.get(f"/api/sessions/{sid}/timings").json()["steps"]
        if s["step"] == "confirm"
    ]
    assert confirm[-1]["ok"] is False
    assert confirm[-1]["error_code"] == "CONFIRM_DERIVED_REQUIRED"


def test_timings_are_deleted_with_session(client):
    sid, _ = scan(client, "case01_clean", "individual")
    assert client.delete(f"/api/sessions/{sid}").status_code == 204
    r = client.get(f"/api/sessions/{sid}/timings")
    assert r.status_code == 404


def test_report_exposes_evaluation_trace_and_provenance(client):
    """XAI (A3): báo cáo có mọi câu trích, các bước đánh giá và dữ liệu nguồn đã dùng."""
    sid, _ = scan(client, "case02_deduction", "individual")
    r = client.post(f"/api/sessions/{sid}/confirm", json=edits_for("case02_deduction"))
    confirmed = r.json()["confirmed"]
    report = client.get(f"/api/sessions/{sid}/report").json()

    provenance = report["provenance"]
    assert provenance["confirmed_hash"] == confirmed["hash"] == report["input_hash"]
    assert provenance["confirmed_version"] == confirmed["version"]
    assert provenance["extraction_id"] == "case02_deduction"
    assert provenance["rules_version"]

    for finding in report["findings"]:
        assert finding["trace"], finding["id"]
        assert all(
            step["text"] and not any(ch.isdigit() for ch in step["text"])
            for step in finding["trace"]
        )
        if finding["quote"]:
            assert finding["quotes"][0] == finding["quote"]
    rule = next(f for f in report["findings"] if f["rule_id"])
    assert rule["trace"][0]["code"] == "RULE_TRIGGERED"
    assert "excluded_items" in report["breakdown"]


def test_chat_requires_login(client):
    sid, _ = scan(client, "case02_deduction", "individual")
    assert client.post(
        f"/api/sessions/{sid}/confirm", json=edits_for("case02_deduction")
    ).is_success
    for r in (
        client.get(f"/api/sessions/{sid}/chat"),
        client.post(f"/api/sessions/{sid}/chat", json={"message": "Phí hồ sơ bao nhiêu?"}),
    ):
        assert r.status_code == 401 and r.json()["detail"]["code"] == "AUTH_REQUIRED"
    # Đăng nhập giữa chừng (phiên khách chưa có chủ) thì hỏi được ngay.
    login(client)
    assert client.post(f"/api/sessions/{sid}/chat", json={"message": "Phí hồ sơ?"}).is_success


def test_chat_requires_confirmed_report(client):
    login(client)
    sid, _ = scan(client, "case02_deduction", "individual")
    r = client.post(f"/api/sessions/{sid}/chat", json={"message": "Phí hồ sơ bao nhiêu?"})
    assert r.status_code == 409 and r.json()["detail"]["code"] == "REPORT_NOT_READY"


def test_chat_answers_and_keeps_history_per_session(client):
    login(client)
    sid, _ = scan(client, "case02_deduction", "individual")
    assert client.post(
        f"/api/sessions/{sid}/confirm", json=edits_for("case02_deduction")
    ).is_success
    before = client.get(f"/api/sessions/{sid}/chat").json()
    r = client.post(f"/api/sessions/{sid}/chat", json={"message": "Phí hồ sơ bao nhiêu?"})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["outcome"] == "answered"
    assert body["questions_left"] == before["questions_left"] - 1
    report = client.get(f"/api/sessions/{sid}/report").json()
    assert body["report_input_hash"] == report["input_hash"]
    turns = client.get(f"/api/sessions/{sid}/chat").json()["turns"]
    assert [t["role"] for t in turns] == ["user", "assistant"]
    assert "chat" in {s["step"] for s in client.get(f"/api/sessions/{sid}/timings").json()["steps"]}

    # Sửa số liệu → báo cáo mới → hội thoại cũ không còn đúng, bị xóa ở câu hỏi sau.
    edits = {**edits_for("case02_deduction"), "based_on_version": 1}
    edits["field_overrides"] = {
        **edits.get("field_overrides", {}),
        "fields.principal_stated": 9_000_000,
    }
    r = client.post(f"/api/sessions/{sid}/confirm", json=edits)
    if r.status_code == 422 and r.json()["detail"]["code"] == "CONFIRM_ACK_REQUIRED":
        edits["acknowledged_warnings"] = [r.json()["detail"]["detail"]["warning"]]
        r = client.post(f"/api/sessions/{sid}/confirm", json=edits)
    assert r.is_success, r.text
    new_report = client.get(f"/api/sessions/{sid}/report").json()
    assert new_report["input_hash"] != report["input_hash"]
    client.post(f"/api/sessions/{sid}/chat", json={"message": "Còn gì cần hỏi?"})
    turns = client.get(f"/api/sessions/{sid}/chat").json()["turns"]
    assert [t["content"] for t in turns if t["role"] == "user"] == ["Còn gì cần hỏi?"]

    assert client.delete(f"/api/sessions/{sid}").status_code == 204
    assert client.get(f"/api/sessions/{sid}/chat").status_code == 404


def test_chat_question_limit(tmp_path):
    config = replace(
        settings,
        app_env="dev",
        auth_dev_login=True,
        llm_provider="fake",
        extraction_mode="fixture",
        demo_mode=False,
        session_dir=tmp_path / "s",
        clause_timeout_s=10,
        chat_max_questions=1,
    )
    with TestClient(create_app(config)) as c:
        login(c)
        sid, _ = scan(c, "case02_deduction", "individual")
        assert c.post(f"/api/sessions/{sid}/confirm", json=edits_for("case02_deduction")).is_success
        assert c.post(f"/api/sessions/{sid}/chat", json={"message": "Câu một?"}).is_success
        r = c.post(f"/api/sessions/{sid}/chat", json={"message": "Câu hai?"})
        assert r.status_code == 429 and r.json()["detail"]["code"] == "CHAT_LIMIT_REACHED"


def test_chat_rejects_empty_or_long_message(client):
    login(client)
    sid, _ = scan(client, "case02_deduction", "individual")
    assert client.post(f"/api/sessions/{sid}/chat", json={"message": ""}).status_code == 422
    assert client.post(f"/api/sessions/{sid}/chat", json={"message": "x" * 1001}).status_code == 422


def test_confirmation_draft_restore_conflict_and_clear(client):
    sid, snap = scan(client, "case01_clean", "individual")
    body = edits_for("case01_clean")
    path = f"/api/sessions/{sid}/confirm/draft"
    revision = snap["draft_revision"]
    saved = client.put(path, json={"revision": revision, "edits": body})
    assert saved.status_code == 200, saved.text
    assert saved.json()["draft_revision"] == revision + 1
    restored = client.get(f"/api/sessions/{sid}/extraction").json()
    assert restored["draft"]["confirmed_fields"] == body["confirmed_fields"]
    assert client.put(path, json={"revision": revision, "edits": body}).status_code == 409
    confirmed = client.post(f"/api/sessions/{sid}/confirm", json=body)
    assert confirmed.status_code == 200, confirmed.text
    assert confirmed.json()["draft"] is None
    assert confirmed.json()["saved_edits"]["confirmed_fields"] == body["confirmed_fields"]


def test_review_outside_scope_allows_confirming_classification(client):
    sid, _ = scan(client, "case01_clean", "individual")
    body = {**edits_for("case01_clean"), "lender_kind": "credit_institution"}
    reviewed = client.post(f"/api/sessions/{sid}/confirm/review", json=body)
    assert reviewed.status_code == 200, reviewed.text
    assert reviewed.json()["scope"] == "out_of_scope"
    saved = client.post(f"/api/sessions/{sid}/confirm", json=body)
    assert saved.status_code == 200 and saved.json()["status"] == "out_of_scope"


def test_user_added_fee_is_confirmed_and_used_in_report(client):
    sid, _ = scan(client, "case01_clean", "individual")
    body = edits_for("case01_clean")
    item = dict(
        label_in_contract="Phí bổ sung",
        raw_text="Người dùng đối chiếu",
        evidence=dict(page=1, clause_id="user", quote=None, bbox=None),
        amount_kind="fixed",
        amount=100000,
        percent=None,
        percent_base=None,
        payer="borrower",
        payee="lender",
        mandatory="yes",
        refundable="no",
        deducted_from_disbursement="no",
        timing="at_disbursement",
        nature="unknown",
        nature_reason="Người dùng bổ sung",
        confidence=0,
    )
    body["manual_money_items"] = [item]
    body["money_item_decisions"] = [
        dict(
            id="manual_1",
            payer="borrower",
            payee="lender",
            amount=100000,
            deducted_from_disbursement="no",
        )
    ]
    body["confirmed_fields"].append("money_items[manual_1]")
    reviewed = client.post(f"/api/sessions/{sid}/confirm/review", json=body)
    assert reviewed.status_code == 200 and not reviewed.json()["issues"], reviewed.text
    saved = client.post(f"/api/sessions/{sid}/confirm", json=body)
    assert saved.status_code == 200, saved.text
    assert saved.json()["confirmed"]["money_items"][0]["amount"] == 100000
    report = client.get(f"/api/sessions/{sid}/report")
    assert report.status_code == 200 and report.json()["numbers"]["total_paid"] == 10400000


def test_resolve_repeated_principal_and_zero_fee_then_get_report(client):
    from app.contracts.extraction import UnaccountedAmount

    sid, snap = scan(client, "case01_clean", "individual")
    session = client.app.state.pipeline.store.get(sid)
    principal = session.extraction.fields.principal_stated.value
    session.extraction.unaccounted_amounts = [
        UnaccountedAmount(
            id="repeated",
            amount=principal,
            raw_text=f"{principal} đồng",
            context=f"Lãi đơn trên gốc {principal} đồng",
            page=1,
            clause_id="c1",
        ),
        UnaccountedAmount(
            id="zero",
            amount=0,
            raw_text="0 đồng",
            context="Phí hồ sơ bằng 0 đồng; không có khoản thu riêng",
            page=1,
            clause_id="c1",
        ),
    ]
    body = edits_for("case01_clean")
    body["review_required"] = True
    url = f"/api/sessions/{sid}/confirm"
    # Checking all core fields cannot skip unresolved occurrences.
    assert client.post(url, json=body).status_code == 422
    body["unaccounted_decisions"] = [
        {"id": "repeated", "action": "part_of_field", "field": "fields.principal_stated"},
        {"id": "zero", "action": "part_of_field", "field": "fields.amount_received"},
    ]
    review = client.post(url + "/review", json=body).json()
    assert review["pending"] == ["unaccounted_amounts[zero]"]
    assert len(review["issues"]) == 1
    assert client.post(url, json=body).status_code == 422
    body["unaccounted_decisions"][1] = {
        "id": "zero",
        "action": "ignore",
        "reason": "Nguồn ghi phí bằng 0, không phát sinh tiền phải trả.",
    }
    review = client.post(url + "/review", json=body).json()
    assert review["pending_count"] == 0 and not review["issues"]
    result = client.post(url, json=body)
    assert result.status_code == 200, result.text
    loan = result.json()["confirmed"]
    assert not loan["money_items"]
    report = client.get(f"/api/sessions/{sid}/report")
    assert report.status_code == 200, report.text
    assert report.json()["input_hash"] == loan["hash"]
    assert report.json()["numbers"]["amount_received"] == principal
