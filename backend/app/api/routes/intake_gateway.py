from fastapi import HTTPException, Request

from app.api.errors import http_error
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
        # Bảng mã → HTTP dùng chung (api/errors.py): thêm 404/410 cho phiên.
        raise http_error(exc) from None
