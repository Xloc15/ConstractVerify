"""Mã hóa nội dung lịch sử ở mức cột (Fernet: AES-128-CBC + HMAC-SHA256)."""

import json
import logging
from pathlib import Path

from cryptography.fernet import Fernet, InvalidToken

from app.contracts.errors import AppError

log = logging.getLogger(__name__)


class Box:
    def __init__(self, key: str):
        try:
            self._fernet = Fernet(key.encode() if isinstance(key, str) else key)
        except (ValueError, TypeError):
            raise AppError(
                "HISTORY_KEY_INVALID",
                "HISTORY_ENCRYPTION_KEY không hợp lệ (cần khóa Fernet 32 byte base64).",
            ) from None

    def seal(self, value) -> str:
        return self._fernet.encrypt(json.dumps(value, ensure_ascii=False).encode()).decode()

    def open(self, token: str):
        try:
            return json.loads(self._fernet.decrypt(token.encode()))
        except InvalidToken:
            raise AppError(
                "HISTORY_KEY_MISMATCH",
                "Không giải mã được lịch sử: khóa mã hóa đã đổi so với lúc lưu.",
            ) from None


def resolve_key(configured: str, app_env: str, key_file: Path) -> str:
    """Khóa từ cấu hình. Chỉ khi dev mới tự tạo khóa (ghi ra file cạnh CSDL) cho tiện chạy thử."""
    if configured:
        return configured
    if app_env != "dev":
        raise AppError(
            "HISTORY_KEY_MISSING",
            'Thiếu HISTORY_ENCRYPTION_KEY. Tạo bằng: python -c "from cryptography.fernet '
            'import Fernet; print(Fernet.generate_key().decode())"',
        )
    if key_file.is_file():
        return key_file.read_text(encoding="ascii").strip()
    key_file.parent.mkdir(parents=True, exist_ok=True)
    key = Fernet.generate_key().decode()
    key_file.write_text(key, encoding="ascii")
    log.warning("Đã tạo khóa mã hóa lịch sử cho dev tại %s (không dùng khi chạy thật)", key_file)
    return key
