"""Nạp .env ở gốc repo cho các script chạy trực tiếp bằng `python` (không cần make/uv).

Biến đã có trong môi trường được giữ nguyên (giống `--env-file`).
"""

import os
from pathlib import Path

ENV_FILE = Path(__file__).resolve().parents[1] / ".env"


def load() -> bool:
    if not ENV_FILE.is_file():
        return False
    for line in ENV_FILE.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip().removeprefix("export ").strip()
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        elif " #" in value:  # chú thích cuối dòng, giống python-dotenv
            value = value.split(" #", 1)[0].rstrip()
        os.environ.setdefault(key, value)
    return True
