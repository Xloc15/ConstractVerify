"""Tài khoản và lịch sử phân tích (ADR 0004 bước 2–5).

Chế độ khách vẫn là mặc định. Lịch sử chỉ lưu khi người dùng đã đăng nhập và chủ động đồng ý;
bản ghi gồm báo cáo, số liệu đã xác nhận và điều khoản đã che dữ liệu cá nhân — không lưu ảnh.
"""

from datetime import datetime
from typing import Literal

from app.contracts.base import ContractModel
from app.contracts.chat import ChatTurn
from app.contracts.enums import Verdict
from app.contracts.report import Report


class AuthUser(ContractModel):
    id: str
    display_name: str
    """Tên gọi (given_name của Google). Không lưu email gốc, chỉ lưu hash."""
    provider: Literal["google", "dev"]


class AuthState(ContractModel):
    """GET /api/auth/me: người đang đăng nhập (null = khách) và cách đăng nhập đang bật."""

    user: AuthUser | None = None
    google_enabled: bool
    dev_login_enabled: bool
    retention_days: int


class DevLoginRequest(ContractModel):
    name: str = "Người dùng thử"


class SaveHistoryRequest(ContractModel):
    session_id: str
    consent: bool
    """Checkbox đồng ý riêng: lưu gì, bao lâu, xóa thế nào (ADR 0004 §2.2)."""


class HistoryItem(ContractModel):
    id: str
    title: str
    """Không chứa tên người: loại hợp đồng + số tiền gốc + kết luận."""
    verdict: Verdict
    created_at: datetime
    expires_at: datetime


class HistoryList(ContractModel):
    items: list[HistoryItem] = []
    retention_days: int


class HistoryChat(ContractModel):
    analysis_id: str
    turns: list[ChatTurn] = []
    questions_left: int


class HistoryDetail(ContractModel):
    item: HistoryItem
    report: Report
    chat: HistoryChat
