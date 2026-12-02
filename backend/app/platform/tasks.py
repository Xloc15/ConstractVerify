"""Bound pending clause jobs without blocking request threads or dropping work silently."""

import threading
from concurrent.futures import Future, ThreadPoolExecutor

from app.contracts.errors import AppError


class BoundedThreadPoolExecutor(ThreadPoolExecutor):
    def __init__(self, *, max_workers=4, max_pending=32, **kwargs):
        super().__init__(max_workers=max_workers, **kwargs)
        self._slots = threading.BoundedSemaphore(max_workers + max_pending)

    def submit(self, fn, /, *args, **kwargs):
        if not self._slots.acquire(blocking=False):
            rejected = Future()
            rejected.set_exception(
                AppError(
                    "LLM_BUSY",
                    "Hệ thống đang bận. Phân tích điều khoản chưa thực hiện; hãy thử lại sau.",
                )
            )
            return rejected
        try:
            future = super().submit(fn, *args, **kwargs)
        except BaseException:
            self._slots.release()
            raise
        future.add_done_callback(lambda _: self._slots.release())
        return future
