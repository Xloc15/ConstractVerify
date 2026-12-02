"""Đăng nhập Google OAuth + đăng nhập thử khi dev (ADR 0004 bước 2)."""

import secrets
from urllib.parse import urlencode

from fastapi import APIRouter, HTTPException, Request, Response
from fastapi.responses import RedirectResponse
from starlette.concurrency import run_in_threadpool

from app.api.auth import (
    COOKIE,
    clear_login_cookie,
    current_user,
    require_user,
    set_login_cookie,
)
from app.api.errors import call, http_error
from app.contracts.account import AuthState, AuthUser, DevLoginRequest
from app.contracts.errors import AppError

router = APIRouter(prefix="/api/auth", tags=["auth"])
STATE_COOKIE = "cv_oauth_state"


def _safe_return(path: str | None) -> str:
    """Chỉ cho quay về đường dẫn nội bộ (chống open redirect)."""
    if not path or not path.startswith("/") or path.startswith("//") or "\\" in path:
        return "/history"
    return path


def _secure(request: Request) -> bool:
    return request.app.state.settings.app_env != "dev"


def _state(request: Request) -> AuthState:
    s = request.app.state.settings
    return AuthState(
        user=current_user(request),
        google_enabled=s.google_enabled,
        dev_login_enabled=s.dev_login_enabled,
        retention_days=s.history_retention_days,
    )


def _login(request: Request, response: Response, user: AuthUser) -> None:
    db = request.app.state.db
    token = db.create_login(user.id)
    set_login_cookie(
        response, token, days=request.app.state.settings.login_days, secure=_secure(request)
    )


@router.get("/me", response_model=AuthState)
def me(request: Request):
    return _state(request)


@router.get("/google/start")
def google_start(request: Request, return_to: str = "/history"):
    google = request.app.state.google
    if google is None:
        raise http_error(
            AppError(
                "AUTH_NOT_CONFIGURED",
                "Chưa cấu hình đăng nhập Google (GOOGLE_CLIENT_ID, GOOGLE_CLIENT_SECRET).",
            )
        )
    state = secrets.token_urlsafe(24)
    response = RedirectResponse(google.authorize_url(state), status_code=302)
    response.set_cookie(
        STATE_COOKIE,
        f"{state}|{_safe_return(return_to)}",
        max_age=600,
        httponly=True,
        secure=_secure(request),
        samesite="lax",
        path="/api/auth",
    )
    return response


@router.get("/google/callback")
async def google_callback(request: Request, code: str = "", state: str = "", error: str = ""):
    saved, _, return_to = (request.cookies.get(STATE_COOKIE) or "").partition("|")
    return_to = _safe_return(return_to)

    def fail(reason: str) -> RedirectResponse:
        sep = "&" if "?" in return_to else "?"
        response = RedirectResponse(
            f"{return_to}{sep}{urlencode({'auth_error': reason})}", status_code=302
        )
        response.delete_cookie(STATE_COOKIE, path="/api/auth")
        return response

    google = request.app.state.google
    if google is None:
        return fail("not_configured")
    if error:
        return fail("cancelled")
    if not code or not saved or not secrets.compare_digest(saved, state):
        return fail("state")
    try:
        profile = await run_in_threadpool(google.profile, code)
        db = request.app.state.db
        user = await run_in_threadpool(
            db.upsert_user, "google", profile.subject, profile.email, profile.name
        )
    except AppError:
        return fail("google")
    response = RedirectResponse(return_to, status_code=302)
    response.delete_cookie(STATE_COOKIE, path="/api/auth")
    _login(request, response, user)
    return response


@router.post("/dev-login", response_model=AuthState)
def dev_login(request: Request, response: Response, body: DevLoginRequest):
    """Chỉ để chạy thử không cần Google: APP_ENV=dev và AUTH_DEV_LOGIN=true."""
    if not request.app.state.settings.dev_login_enabled:
        raise HTTPException(404, detail={"code": "NOT_FOUND", "message_vi": "Không có."})
    user = call(request.app.state.db.upsert_user, "dev", body.name, None, body.name)
    _login(request, response, user)
    request.state.user = user
    return _state(request)


@router.post("/logout", status_code=204)
def logout(request: Request):
    request.app.state.db.logout(request.cookies.get(COOKIE))
    response = Response(status_code=204)
    clear_login_cookie(response)
    return response


@router.delete("/me", status_code=204)
def delete_account(request: Request):
    """Xóa tài khoản và toàn bộ lịch sử ngay lập tức (ADR 0004 §3.2)."""
    user = require_user(request)
    request.app.state.db.delete_user(user.id)
    response = Response(status_code=204)
    clear_login_cookie(response)
    return response
