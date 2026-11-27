"""Điểm vào FastAPI. Router của từng phần được include tại đây (Phan_cong.md §4)."""

from fastapi import FastAPI

from app.config import settings

app = FastAPI(title="ConstractVerify", version="0.1.0")


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok", "env": settings.app_env}
