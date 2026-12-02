"""Chuỗi LLM dự phòng: thử lần lượt từng nhà cung cấp, bên nào lỗi thì chuyển bên sau.

Dùng khi nhóm chạy bằng nhiều key miễn phí có hạn mức: hết lượt bên này (429) thì tự dùng bên khác.
Bên vừa lỗi bị tạm bỏ qua một thời gian (cooldown) để các request sau không phí thời gian thử lại.
Nếu mọi bên đều đang cooldown, vẫn thử lại tất cả theo thứ tự (biết đâu đã hồi hạn mức).
"""

import logging
import threading
import time
from contextvars import ContextVar

from pydantic import ValidationError

from app.contracts.errors import AppError

from .budget import consume_attempt, event, provider_attempt

log = logging.getLogger(__name__)

COOLDOWN_S = {
    "VISION_RATE_LIMIT": 120,
    "VISION_AUTH_ERROR": 3600,
    "VISION_MODEL_UNAVAILABLE": 3600,
    "VISION_API_ERROR": 30,
    "VISION_TIMEOUT": 30,
    "LLM_RATE_LIMITED": 120,
    "LLM_AUTH_ERROR": 3600,
    "LLM_BAD_REQUEST": 3600,
    "LLM_CONNECTION_ERROR": 30,
    "LLM_TIMEOUT": 30,
    "LLM_API_ERROR": 30,
}
"""Giây bỏ qua một bên sau lỗi. Lỗi không có ở đây (vd. output sai schema) không bị cooldown."""


def _ms(started: float) -> int:
    return int((time.monotonic() - started) * 1000)


class FallbackLLM:
    def __init__(self, clients: list, clock=time.monotonic):
        if not clients:
            raise ValueError("FallbackLLM cần ít nhất một client")
        self.clients = list(clients)
        self._clock = clock
        self._until: dict[int, float] = {}
        self._lock = threading.Lock()
        self._last_used = ContextVar(f"llm_used_{id(self)}", default=None)

    @property
    def last_used(self):
        return self._last_used.get()

    @property
    def model(self) -> str:
        """Model vừa trả kết quả (ghi vào meta); trước lần gọi đầu là cả chuỗi."""
        return self.last_used or ",".join(c.label for c in self.clients)

    def _order(self) -> list[int]:
        now = self._clock()
        with self._lock:
            ready = [i for i in range(len(self.clients)) if self._until.get(i, 0) <= now]
            cooling = [i for i in range(len(self.clients)) if i not in ready]
        return ready or cooling

    def _cool(self, index: int, code: str) -> None:
        seconds = COOLDOWN_S.get(code)
        if seconds:
            with self._lock:
                self._until[index] = self._clock() + seconds

    def complete(self, *, prompt, response_model, images=(), feedback=None):
        last_error: Exception | None = None
        for index in self._order():
            consume_attempt()
            client = self.clients[index]
            started = time.monotonic()
            try:
                with provider_attempt():
                    result = client.complete(
                        prompt=prompt,
                        response_model=response_model,
                        images=images,
                        feedback=feedback,
                    )
                    event(client.label, "accepted", _ms(started), index)
            except AppError as exc:
                event(client.label, exc.code, _ms(started), index)
                if exc.code in {
                    "VISION_RECITATION",
                    "VISION_CONTENT_BLOCKED",
                    "VISION_BUDGET_EXHAUSTED",
                }:
                    raise  # A content refusal is not a transient outage.
                self._cool(index, exc.code)
                log.warning("LLM %s lỗi %s → thử bên tiếp theo", client.label, exc.code)
                last_error = exc
                continue
            except ValidationError as exc:
                event(client.label, "INVALID_SCHEMA", _ms(started), index)
                log.warning("LLM %s trả sai schema → thử bên tiếp theo", client.label)
                last_error = exc
                continue
            if self.last_used != client.label:
                log.info("LLM đang dùng: %s", client.label)
            self._last_used.set(client.label)
            return result
        if isinstance(last_error, AppError) and len(self.clients) > 1:
            raise AppError(
                "LLM_ALL_PROVIDERS_FAILED",
                "Tất cả dịch vụ AI đã cấu hình đều đang lỗi hoặc hết lượt. Vui lòng thử lại sau.",
                {"last_error": last_error.code, "tried": [c.label for c in self.clients]},
            ) from None
        raise last_error  # 1 bên: giữ nguyên lỗi gốc; sai schema: để module tự retry
