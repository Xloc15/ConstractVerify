from fastapi.testclient import TestClient

from app.main import app


def test_no_pipeline_returns_explicit_503():
    # Không chạy lifespan (không dùng `with`) → composition root chưa gắn pipeline.
    response = TestClient(app).get("/api/sessions/test/extraction")
    assert response.status_code == 503
    assert response.json()["detail"]["code"] == "INTAKE_PIPELINE_UNAVAILABLE"


def test_wired_pipeline_rejects_unknown_session():
    with TestClient(app) as client:
        response = client.get("/api/sessions/test/extraction")
    assert response.status_code == 404
    assert response.json()["detail"]["code"] == "SESSION_NOT_FOUND"


def test_http_calls_pipeline_not_modules():
    class PipelineSpy:
        def __init__(self):
            self.calls = []

        def extract(self, session_id, lender):
            self.calls.append((session_id, lender))
            return {"session_id": session_id, "status": "extracting"}

    spy = PipelineSpy()
    app.state.intake_pipeline = spy
    try:
        response = TestClient(app).post(
            "/api/sessions/test/extraction", json={"lender_kind": "individual"}
        )
        assert response.status_code == 200
        assert spy.calls == [("test", "individual")]
    finally:
        del app.state.intake_pipeline
