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

        data.update(
            prompt_tokens=first("prompt_tokens", "input_tokens", "promptTokenCount"),
            completion_tokens=first("completion_tokens", "output_tokens", "candidatesTokenCount"),
        )


def event(model, outcome, ms=None):
    row = {
        "model": model,
        "outcome": outcome,
        "ms": ms,
        "prompt_tokens": None,
        "completion_tokens": None,
        **(_usage.get() or {}),
    }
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
