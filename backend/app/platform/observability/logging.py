"""Log JSON, đo thời gian từng module, che CCCD/SĐT (NFR-4, Phan_cong §5.4)."""

import json
import logging
import re
import time
from collections.abc import Callable
from contextlib import contextmanager
from datetime import UTC, datetime

_PII = [
    (re.compile(r"(?<!\d)\d{12}(?!\d)"), "[CCCD]"),
    (re.compile(r"(?<!\d)\d{9}(?!\d)"), "[CMND]"),
    (re.compile(r"(?<!\d)(?:0|\+84)\d{9}(?!\d)"), "[SĐT]"),
]


def mask(text: str) -> str:
    for pattern, label in _PII:
        text = pattern.sub(label, text)
    return text


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        data = {
            "ts": self.formatTime(record, "%Y-%m-%dT%H:%M:%S"),
            "level": record.levelname,
            "logger": record.name,
            "msg": mask(record.getMessage()),
        }
        for key in ("session_id", "step", "duration_ms", "code"):
            if hasattr(record, key):
                data[key] = getattr(record, key)
        if record.exc_info:
            data["exc"] = mask(self.formatException(record.exc_info))
        return json.dumps(data, ensure_ascii=False)


def setup(level: str = "INFO") -> None:
    handler = logging.StreamHandler()
    handler.setFormatter(JsonFormatter())
    root = logging.getLogger("app")
    root.handlers[:] = [handler]
    root.setLevel(level)
    root.propagate = False


TimingSink = Callable[[str, datetime, float, str | None], None]
"""(step, started_at UTC, duration_ms, error_code | None). error_code=None nghĩa là thành công."""


@contextmanager
def timed(
    logger: logging.Logger,
    module: str,
    session_id: str | None = None,
    sink: TimingSink | None = None,
):
    started_at = datetime.now(UTC)
    start = time.perf_counter()
    error: str | None = None
    try:
        yield
    except BaseException as exc:
        # Chỉ ghi mã lỗi (AppError.code) hoặc tên lớp exception; không ghi thông điệp/nội dung.
        error = getattr(exc, "code", None) or type(exc).__name__
        raise
    finally:
        duration = round((time.perf_counter() - start) * 1000, 1)
        extra = {"step": module, "session_id": session_id, "duration_ms": duration}
        if error:
            extra["code"] = error
        logger.info("module done" if error is None else "module failed", extra=extra)
        if sink is not None:
            sink(module, started_at, duration, error)
