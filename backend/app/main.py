"""Điểm vào FastAPI. Router của từng phần được include tại đây (Phan_cong.md §4)."""

import asyncio
from contextlib import asynccontextmanager, suppress

from fastapi import FastAPI

from app.api.routes.chat import router as chat_router
from app.api.routes.dev import router as dev_router
from app.api.routes.hung import router as hung_router
from app.api.routes.report import router as report_router
from app.api.routes.sessions import router as sessions_router
from app.config import Settings, settings
from app.pipeline.factory import build_pipeline
from app.platform.observability.logging import setup as setup_logging


def create_app(config: Settings = settings) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        setup_logging()
        pipeline = build_pipeline(config)  # knowledge sai → lỗi ngay, app không khởi động
        app.state.settings = config
        app.state.pipeline = pipeline
        app.state.intake_pipeline = pipeline  # port cho route của Hưng (contracts/intake_api.py)

        async def expire_sessions():
            while True:
                await asyncio.sleep(10)
                await asyncio.to_thread(pipeline.store.purge_expired)

        sweeper = asyncio.create_task(expire_sessions())
        try:
            yield
        finally:
            sweeper.cancel()
            with suppress(asyncio.CancelledError):
                await sweeper
            pipeline.executor.shutdown(wait=False, cancel_futures=True)
            pipeline.store.close()
            del app.state.pipeline, app.state.intake_pipeline, app.state.settings

    app = FastAPI(title="ConstractVerify", version="0.1.0", lifespan=lifespan)
    app.include_router(sessions_router)
    app.include_router(hung_router)
    app.include_router(report_router)
    app.include_router(chat_router)
    if config.app_env == "dev":
        app.include_router(dev_router)

    @app.get("/api/health")
    def health() -> dict[str, str]:
        return {"status": "ok", "env": config.app_env}

    return app


app = create_app()
