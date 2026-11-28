"""Interface LLMClient (Lộc). Các bản real / fake / replay cài đặt interface này.

Module dùng LLM nhận client qua tham số, không tự khởi tạo (Phan_cong.md §5.3).
Interface trùng với `contracts/intake.py::VisionClient` của Hưng, nên
`providers/openai.py::OpenAIVisionClient` dùng được cho cả LLM #1 (có ảnh) lẫn #2, #3 (chỉ chữ).
"""

from collections.abc import Sequence
from typing import Protocol, TypeVar

from pydantic import BaseModel

ResponseT = TypeVar("ResponseT", bound=BaseModel)


class LLMClient(Protocol):
    model: str
    """Tên model, ghi vào meta để replay và đánh giá."""

    def complete(
        self,
        *,
        prompt: str,
        response_model: type[ResponseT],
        images: Sequence[str] = (),
        feedback: str | None = None,
    ) -> ResponseT:
        """Gọi LLM với structured output theo `response_model`.

        `images`: đường dẫn ảnh JPEG cục bộ (chỉ LLM #1). `feedback`: thông báo lỗi lần trước
        khi module retry. Lỗi mạng/API → `AppError`, không trả dữ liệu giả.
        """
        ...
