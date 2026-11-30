"""Câu phản hồi gửi lại LLM khi output sai, để lần thử lại biết chính xác sai ở đâu."""

from pydantic import ValidationError

MAX_ERRORS = 8


def validation_feedback(exc: Exception, hint: str) -> str:
    """Liệt kê vị trí + lý do lỗi (không kèm giá trị, tránh lặp lại nội dung hợp đồng)."""
    lines = [f"Output lần trước không hợp lệ. {hint}"]
    if isinstance(exc, ValidationError):
        errors = exc.errors(include_input=False, include_url=False)
        for error in errors[:MAX_ERRORS]:
            where = ".".join(str(part) for part in error["loc"]) or "(gốc)"
            lines.append(f"- {where}: {error['msg']}")
        if len(errors) > MAX_ERRORS:
            lines.append(f"- … và {len(errors) - MAX_ERRORS} lỗi khác cùng kiểu")
    else:
        lines.append(f"- {exc}")
    lines.append("Sửa đúng các chỗ trên, giữ nguyên phần đã đúng, trả lại toàn bộ JSON.")
    return "\n".join(lines)
