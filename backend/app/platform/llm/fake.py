"""FakeLLM: trả response soạn sẵn, dùng cho test và chạy local không cần API key."""

from collections.abc import Callable, Sequence
from typing import Any

from pydantic import BaseModel

from app.contracts.errors import AppError

Responder = Callable[[str, Sequence[str]], Any]


class FakeLLM:
    """`responses`: tên response_model → dữ liệu (dict/model) hoặc hàm (prompt, images) → dữ liệu.

    Ghi lại mọi lần gọi trong `calls` để test kiểm tra prompt.
    """

    def __init__(self, responses: dict[str, Any] | None = None, model: str = "fake"):
        self.model = model
        self.responses = dict(responses or {})
        self.calls: list[dict[str, Any]] = []

    def complete(self, *, prompt, response_model, images=(), feedback=None):
        self.calls.append(
            {
                "prompt": prompt,
                "images": list(images),
                "feedback": feedback,
                "response_model": response_model.__name__,
            }
        )
        if response_model.__name__ not in self.responses:
            raise AppError(
                "LLM_FAKE_NO_RESPONSE",
                "Chế độ giả lập chưa có dữ liệu cho bước này.",
                {"response_model": response_model.__name__},
            )
        data = self.responses[response_model.__name__]
        if callable(data):
            data = data(prompt, images)
        if isinstance(data, BaseModel):
            data = data.model_dump(mode="json")
        return response_model.model_validate(data)
