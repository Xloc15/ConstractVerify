"""Interface LLMClient (Lộc). Các bản real / fake / replay cài đặt interface này.

Module dùng LLM nhận client qua tham số, không tự khởi tạo (Phan_cong.md §5.3).
"""

from typing import Protocol


class LLMClient(Protocol):
    """TODO (Lộc, ngày 1–2): chốt phương thức.

    Ví dụ: gọi LLM với JSON schema và trả output đã validate.
    """
