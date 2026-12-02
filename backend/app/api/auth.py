"""Người dùng hiện tại và kiểm tra chủ sở hữu phiên (ADR 0004 bước 2–3).

Middleware đặt `request.state.user` (None = khách) cho mọi request /api/*. Phiên tạo khi đã
đăng nhập (hoặc đã lưu vào lịch sử) chỉ người đó truy cập được; phiên khách giữ nguyên cơ chế
capability URL. Sai chủ trả 404 như phiên không tồn tại, để không lộ phiên của người khác.
"""

import re

from fastapi import HTTPException, Request, Response
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool

from app.contracts.account import AuthUser
from app.contracts.errors import AppError

COOKIE = "cv_auth"
SESSION_PATH = re.compile(r"^/api/sessions/([^/]+)")


def set_login_cookie(response: Response, token: str, *, days: int, secure: bool) -> None:
    response.set_cookie(
        COOKIE,
        token,
        max_age=days * 86400,
        httponly=True,
        secure=secure,
        samesite="lax",
        path="/",
    )


def clear_login_cookie(response: Response) -> None:
    response.delete_cookie(COOKIE, path="/")


def current_user(request: Request) -> AuthUser | None:
    return getattr(request.state, "user", None)


def require_user(
    request: Request, message_vi: str = "Hãy đăng nhập để dùng lịch sử."
) -> AuthUser:
    user = current_user(request)
    if user is None:
        raise HTTPException(401, detail={"code": "AUTH_REQUIRED", "message_vi": message_vi})
    return user


async def auth_middleware(request: Request, call_next):
    if not request.url.path.startswith("/api/"):
        return await call_next(request)
    db = getattr(request.app.state, "db", None)
    token = request.cookies.get(COOKIE)
    user = None
    if db is not None and token:
        try:
            user = await run_in_threadpool(db.user_for_token, token)
        except AppError:
            user = None
    request.state.user = user
    match = SESSION_PATH.match(request.url.path)
    pipeline = getattr(request.app.state, "pipeline", None)
    if match and pipeline is not None:
        try:
            owner = pipeline.store.get(match.group(1)).owner_id
        except AppError:
            owner = None  # phiên không có/hết hạn: để route trả lỗi chuẩn
        if owner is not None and (user is None or user.id != owner):
            return JSONResponse(
                status_code=404,
                content={
                    "detail": {
                        "code": "SESSION_NOT_FOUND",
                        "message_vi": "Không tìm thấy phiên. Hãy đăng nhập đúng tài khoản "
                        "hoặc bắt đầu lại.",
                    }
                },
            )
    return await call_next(request)
