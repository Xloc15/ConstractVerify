"""AppError → HTTP. Body thống nhất: {"detail": {"code", "message_vi", "detail"}}

(Phan_cong §5.4)
"""

from fastapi import HTTPException

from app.contracts.errors import AppError

_EXACT = {
    "SESSION_NOT_FOUND": 404,
    "PAGE_NOT_FOUND": 404,
    "DEV_CASE_NOT_FOUND": 404,
    "SESSION_EXPIRED": 410,
    "REPORT_NOT_READY": 409,
    "SESSION_NO_PAGES": 409,
    "CONFIRM_NOT_READY": 409,
    "EXTRACTION_IN_PROGRESS": 409,
    "EXTRACTION_INTERNAL_ERROR": 500,
    "CHAT_LIMIT_REACHED": 429,
    "HISTORY_NOT_FOUND": 404,
    "AUTH_REQUIRED": 401,
    "AUTH_FAILED": 401,
    "AUTH_NOT_CONFIGURED": 503,
    "HISTORY_KEY_MISMATCH": 500,
}


def status_for(code: str) -> int:
    if code in _EXACT:
        return _EXACT[code]
    if code.endswith(("CONFLICT", "STALE")):
        return 409
    if code.startswith(("VISION_", "LLM_")):
        return 503
    return 422


def http_error(exc: AppError) -> HTTPException:
    return HTTPException(
        status_for(exc.code),
        detail={"code": exc.code, "message_vi": exc.message_vi, "detail": exc.detail},
    )


def call(function, *args):
    try:
        return function(*args)
    except AppError as exc:
        raise http_error(exc) from None
