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

from .budget import consume_attempt, current_step, event, progress, provider_attempt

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
    def __init__(self, clients: list, clock=time.monotonic, sleep=time.sleep):
        if not clients:
            raise ValueError("FallbackLLM cần ít nhất một client")
        self.clients = list(clients)
        self._clock = clock
        self._sleep = sleep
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
            client = self.clients[index]
            try:
                result = self._try(index, prompt, response_model, images, feedback)
            except AppError as exc:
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

    def _try(self, index, prompt, response_model, images, feedback):
        """Gọi một bên; lỗi quá tải (502/503) thì chờ rồi thử lại chính bên đó.

        Bên trả 502/503 đã từ chối trước khi xử lý nên không tính token; thử lại rẻ hơn chuyển
        sang bên dự phòng (tốn trọn một lượt token, thường chậm hơn). Lượt thử lại không trừ vào
        giới hạn số lượt gọi của hồ sơ, vì giới hạn đó để chặn chi phí token.
        """
        client = self.clients[index]
        for retry in range(len(OVERLOAD_BACKOFF_S) + 1):
            if retry == 0:
                consume_attempt()
            progress(
                "llm_start",
                step=current_step(),
                model=client.label,
                fallback_index=index,
                attempt=retry + 1,
            )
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
                    return result
            except AppError as exc:
                event(client.label, exc.code, _ms(started), index)
                if retry < len(OVERLOAD_BACKOFF_S) and _overloaded(exc):
                    log.warning(
                        "LLM %s quá tải (%s) → chờ %ss rồi thử lại",
                        client.label,
                        exc.code,
                        OVERLOAD_BACKOFF_S[retry],
                    )
                    progress(
                        "llm_wait",
                        step=current_step(),
                        model=client.label,
                        fallback_index=index,
                        count=OVERLOAD_BACKOFF_S[retry],
                    )
                    self._sleep(OVERLOAD_BACKOFF_S[retry])
                    continue
                raise
            except ValidationError:
                event(client.label, "INVALID_SCHEMA", _ms(started), index)
                raise
        raise AssertionError("unreachable")


OVERLOAD_BACKOFF_S = (3, 8)
"""Giây chờ trước mỗi lượt thử lại khi bên đó quá tải (Gemini 503 xảy ra rất thường xuyên)."""


def _overloaded(exc: AppError) -> bool:
    status = exc.detail.get("status_code") or exc.detail.get("http_status")
    return exc.code in {"LLM_API_ERROR", "VISION_API_ERROR"} and status in {502, 503}
