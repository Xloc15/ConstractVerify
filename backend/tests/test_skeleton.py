"""Kiểm tra khung repo: app khởi động được, mọi module có service.run."""

import importlib

import pytest
from fastapi.testclient import TestClient

from app.main import app

MODULES = [
    "ingest",
    "extraction",
    "classify",
    "confirm",
    "rule_engine",
    "clause_analysis",
    "aggregate",
    "explain",
    "output_guard",
]


def test_health() -> None:
    response = TestClient(app).get("/api/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


@pytest.mark.parametrize("name", MODULES)
def test_module_has_service_run(name: str) -> None:
    service = importlib.import_module(f"app.modules.{name}.service")
    assert callable(service.run)
