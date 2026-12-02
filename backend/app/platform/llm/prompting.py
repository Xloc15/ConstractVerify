"""Nén dữ liệu đưa vào prompt để giảm token, không đổi ý nghĩa.

Số đo thật (02/12/2026): khoảng một nửa prompt đọc hợp đồng là JSON schema/hướng dẫn tĩnh gửi
lặp lại ở mọi lượt gọi, và JSON thụt lề (`indent=1`) tốn token cho khoảng trắng.
"""

import json
from typing import Any


def compact_json(value: Any) -> str:
    """JSON không khoảng trắng thừa, giữ nguyên tiếng Việt (không escape \\uXXXX)."""
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), default=str)


def minify_schema(node: Any) -> Any:
    """Bỏ phần JSON Schema không giúp model: `title` (trùng tên trường), `default: null`,
    `additionalProperties: false` (code vẫn kiểm tra trường lạ bằng Pydantic).

    Giữ `description`, `examples`, `enum`, `pattern`, ràng buộc số: các phần này định hướng output.
    """
    if isinstance(node, dict):
        out = {}
        for key, value in node.items():
            if key == "title" and isinstance(value, str):
                continue
            if key == "default" and value is None:
                continue
            if key == "additionalProperties" and value is False:
                continue
            out[key] = minify_schema(value)
        return out
    if isinstance(node, list):
        return [minify_schema(v) for v in node]
    return node
