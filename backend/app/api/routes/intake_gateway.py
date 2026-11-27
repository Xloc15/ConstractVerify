from fastapi import HTTPException, Request

from app.contracts.errors import AppError
from app.contracts.intake_api import IntakePipeline


def gateway(request: Request) -> IntakePipeline:
    instance = getattr(request.app.state, "intake_pipeline", None)
    if instance is None:
        raise HTTPException(
            503,
            detail={
                "code": "INTAKE_PIPELINE_UNAVAILABLE",
                "message_vi": "Khung pipeline chưa được kết nối. Đang chờ tích hợp từ Lộc.",
                "detail": {},
            },
        )
    return instance


def invoke(function, *args):
    try:
        return function(*args)
    except AppError as exc:
        status = 409 if exc.code.endswith(("CONFLICT", "STALE")) else 422
        raise HTTPException(
            status, detail={"code": exc.code, "message_vi": exc.message_vi, "detail": exc.detail}
        ) from None
