"""Log JSON, đo thời gian từng module, che CCCD/SĐT (NFR-4, Phan_cong §5.4)."""

import json
import logging
import re
import time
from contextlib import contextmanager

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


@contextmanager
def timed(logger: logging.Logger, module: str, session_id: str | None = None):
    start = time.perf_counter()
    try:
        yield
    finally:
        logger.info(
            "module done",
            extra={
                "step": module,
                "session_id": session_id,
                "duration_ms": round((time.perf_counter() - start) * 1000, 1),
            },
        )
