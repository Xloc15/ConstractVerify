"""Request-local limits shared across page reading, fallback and facts extraction."""

import time
from contextlib import contextmanager
from contextvars import ContextVar

from app.contracts.errors import AppError

_current = ContextVar("llm_request_budget", default=None)


class Budget:
    def __init__(self, calls, seconds):
        self.events = []
        self.remaining = calls
        self.deadline = time.monotonic() + seconds

    def finish(self):
        if time.monotonic() >= self.deadline:
            raise AppError("VISION_BUDGET_EXHAUSTED", "Đã hết thời gian xử lý hồ sơ.")

    def check(self):
        if self.remaining <= 0 or time.monotonic() >= self.deadline:
            raise AppError(
                "VISION_BUDGET_EXHAUSTED",
                "Đã hết giới hạn xử lý hồ sơ. Hãy thử lại hoặc chia nhỏ hồ sơ.",
            )

    def consume(self):
        self.check()
        self.remaining -= 1


def consume_attempt():
    budget = _current.get()
    if budget is not None:
        budget.consume()


def event(model, outcome):
    budget = _current.get()
    if budget is not None:
        budget.events.append(f"{model}:{outcome}")


def events():
    budget = _current.get()
    return list(budget.events) if budget is not None else []


@contextmanager
def scope(calls, seconds):
    token = _current.set(Budget(calls, seconds))
    try:
        yield _current.get()
    finally:
        _current.reset(token)
