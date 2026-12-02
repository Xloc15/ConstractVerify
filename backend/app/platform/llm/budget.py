"""Request-local, thread-safe accounting. No document content is recorded."""

import logging
import threading
import time
from contextlib import contextmanager
from contextvars import ContextVar

from app.contracts.errors import AppError

_current = ContextVar("llm_request_budget", default=None)
_events = ContextVar("llm_attempt_events", default=None)
_http_started = ContextVar("llm_http_started", default=None)
_usage = ContextVar("llm_usage", default=None)
_step = ContextVar("llm_step", default=None)
_progress = ContextVar("llm_progress_sink", default=None)

# Mã lỗi xảy ra SAU khi nhà cung cấp đã trả response (khác lỗi gửi/chờ request).
RESPONSE_ERRORS = {"LLM_NO_OUTPUT", "LLM_OUTPUT_TRUNCATED", "LLM_CONTENT_FILTERED"}


class Budget:
    def __init__(self, calls, seconds):
        self.events = []
        self.remaining = calls
        self.deadline = time.monotonic() + seconds
        self.lock = threading.RLock()

    def finish(self):
        if time.monotonic() >= self.deadline:
            logging.getLogger(__name__).warning("vision_completed_after_deadline")

    def check(self):
        with self.lock:
            if self.remaining <= 0 or time.monotonic() >= self.deadline:
                raise AppError(
                    "VISION_BUDGET_EXHAUSTED", "Đã hết giới hạn xử lý hồ sơ. Hãy thử lại."
                )

    def consume(self):
        with self.lock:
            self.check()
            self.remaining -= 1


def consume_attempt():
    budget = _current.get()
    if budget is not None:
        budget.consume()


def active_budget():
    return _current.get() is not None


def configured_timeout(value, default: float = 60.0) -> float:
    """Số giây chờ đọc của một client SDK.

    OpenAI SDK giữ nguyên kiểu đã truyền vào: `float` khi dựng bằng số giây, `httpx.Timeout`
    khi dựng bằng object. Đọc `.read` trên float từng làm vision_pages hỏng ngay lượt đầu.
    """
    read = getattr(value, "read", value)
    try:
        seconds = float(read)
    except (TypeError, ValueError):
        return default
    return seconds if seconds > 0 else default


def timeout_seconds(configured):
    budget = _current.get()
    if budget is None:
        return configured
    left = budget.deadline - time.monotonic()
    if left <= 0:
        raise AppError("VISION_BUDGET_EXHAUSTED", "Đã hết thời gian xử lý hồ sơ.")
    return min(float(configured), left)


def http_attempt():
    # Fallback reserved the first call; schema fallback/retries reserve another.
    state = _http_started.get()
    if state is None:
        consume_attempt()
    elif state[0]:
        consume_attempt()
    else:
        state[0] = True


@contextmanager
def provider_attempt():
    token = _http_started.set([False])
    usage_token = _usage.set({})
    try:
        yield
    finally:
        _usage.reset(usage_token)
        _http_started.reset(token)


def record_usage(usage):
    data = _usage.get()
    if data is not None and usage is not None:
        get = usage.get if isinstance(usage, dict) else lambda k: getattr(usage, k, None)

        def first(*keys):
            return next((get(key) for key in keys if get(key) is not None), None)

        details = first("completion_tokens_details", "output_tokens_details")
        if details is not None and not isinstance(details, dict):
            details = {"reasoning_tokens": getattr(details, "reasoning_tokens", None)}
        data.update(
            prompt_tokens=first("prompt_tokens", "input_tokens", "promptTokenCount"),
            completion_tokens=first("completion_tokens", "output_tokens", "candidatesTokenCount"),
            reasoning_tokens=first("thoughtsTokenCount") or (details or {}).get("reasoning_tokens"),
        )


def phase_for(outcome: str) -> str:
    """ok | request (lỗi khi gửi/chờ) | response (có response nhưng rỗng/bị cắt/bị lọc) |
    validate (JSON hỏng hoặc sai schema)."""
    if outcome == "accepted":
        return "ok"
    if outcome == "INVALID_SCHEMA":
        return "validate"
    return "response" if outcome in RESPONSE_ERRORS else "request"


def event(model, outcome, ms=None, fallback_index=None):
    """Một lượt thử một provider. Không chứa prompt, ảnh hay nội dung response."""
    row = {
        "step": _step.get(),
        "model": model,
        "fallback_index": fallback_index,
        "outcome": outcome,
        "phase": phase_for(outcome),
        "ms": ms,
        "prompt_tokens": None,
        "completion_tokens": None,
        "reasoning_tokens": None,
        **(_usage.get() or {}),
    }
    progress(
        "llm_result",
        step=row["step"],
        model=model,
        fallback_index=fallback_index,
        outcome=outcome,
        ms=ms,
    )
    local = _events.get()
    if local is not None:
        local.append(row)
    budget = _current.get()
    if budget is not None:
        with budget.lock:
            budget.events.append(row)
    logging.getLogger(__name__).info("llm_attempt %s", row)


def events():
    data = _events.get()
    if data is None:
        budget = _current.get()
        data = budget.events if budget else []
    return [f"{r['model']}:{r['outcome']}" for r in data]


def metrics():
    return list(_events.get() or [])


def current_step():
    return _step.get()


def progress(code: str, **info) -> None:
    """Báo tiến độ cho giao diện (nếu có nơi nhận). Chỉ mã/số đo; lỗi ở nơi nhận bị bỏ qua."""
    sink = _progress.get()
    if sink is None:
        return
    try:
        sink(code, info)
    except Exception:  # noqa: BLE001 — tiến độ không bao giờ được làm hỏng lượt đọc
        logging.getLogger(__name__).warning("progress_sink_failed", exc_info=True)


@contextmanager
def progress_sink(sink):
    """Nhận sự kiện tiến độ trong khối này (kể cả các thread chạy bằng copy_context)."""
    token = _progress.set(sink)
    try:
        yield
    finally:
        _progress.reset(token)


@contextmanager
def llm_step(name: str):
    """Đặt tên bước (read_page, extract, extract_facts…) cho các lượt gọi bên trong."""
    token = _step.set(name)
    try:
        yield
    finally:
        _step.reset(token)


@contextmanager
def attempt_log():
    token = _events.set([])
    try:
        yield
    finally:
        _events.reset(token)


@contextmanager
def scope(calls, seconds):
    token = _current.set(Budget(calls, seconds))
    try:
        yield _current.get()
    finally:
        _current.reset(token)
