"""Đăng nhập Google OAuth 2.0 (authorization code, phía server) — ADR 0004 §6 câu 1.

Không tự kiểm chữ ký id_token: mã `code` được đổi trực tiếp với Google qua HTTPS bằng
client_secret, rồi lấy thông tin người dùng từ endpoint userinfo của Google. Không ghi log token.
"""

import logging
from dataclasses import dataclass
from urllib.parse import urlencode

import httpx

from app.contracts.errors import AppError

log = logging.getLogger(__name__)

AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"
USERINFO_URL = "https://openidconnect.googleapis.com/v1/userinfo"


@dataclass(frozen=True)
class GoogleProfile:
    subject: str
    email: str | None
    name: str


class GoogleOAuth:
    def __init__(self, client_id: str, client_secret: str, redirect_uri: str, http=None):
        self.client_id = client_id
        self.client_secret = client_secret
        self.redirect_uri = redirect_uri
        self._http = http

    def authorize_url(self, state: str) -> str:
        return (
            AUTH_URL
            + "?"
            + urlencode(
                {
                    "client_id": self.client_id,
                    "redirect_uri": self.redirect_uri,
                    "response_type": "code",
                    "scope": "openid email profile",
                    "state": state,
                    "prompt": "select_account",
                }
            )
        )

    def profile(self, code: str) -> GoogleProfile:
        client = self._http or httpx.Client(timeout=15)
        try:
            token = client.post(
                TOKEN_URL,
                data={
                    "code": code,
                    "client_id": self.client_id,
                    "client_secret": self.client_secret,
                    "redirect_uri": self.redirect_uri,
                    "grant_type": "authorization_code",
                },
            )
            if token.status_code != 200:
                log.warning("google_token_failed status=%s", token.status_code)
                raise AppError("AUTH_FAILED", "Google từ chối đăng nhập. Hãy thử lại.")
            access = token.json().get("access_token")
            info = client.get(USERINFO_URL, headers={"Authorization": f"Bearer {access}"})
            if info.status_code != 200:
                log.warning("google_userinfo_failed status=%s", info.status_code)
                raise AppError("AUTH_FAILED", "Không lấy được thông tin tài khoản Google.")
            data = info.json()
        except httpx.HTTPError:
            raise AppError("AUTH_FAILED", "Không kết nối được Google. Hãy thử lại.") from None
        finally:
            if self._http is None:
                client.close()
        if not data.get("sub"):
            raise AppError("AUTH_FAILED", "Tài khoản Google không hợp lệ.")
        email = data.get("email") if data.get("email_verified") else None
        return GoogleProfile(
            subject=str(data["sub"]),
            email=email,
            name=data.get("given_name") or data.get("name") or "Bạn",
        )
