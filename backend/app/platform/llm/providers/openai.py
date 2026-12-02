"""Client OpenAI (Responses API + structured output) cho cả LLM #1 (ảnh) và #2, #3 (chữ).

Dựng ở composition root (`pipeline/factory.py`), không tự đọc biến môi trường.
Không log prompt, ảnh, response hay API key; chỉ log loại lỗi, HTTP status và request id.
"""

import base64
import logging
from pathlib import Path

import openai
from openai import OpenAI

from app.contracts.errors import AppError

from ..budget import active_budget, http_attempt, record_usage, timeout_seconds

log = logging.getLogger(__name__)

DEFAULT_TIMEOUT_S = 60.0
DEFAULT_MAX_RETRIES = 2
"""SDK tự retry (có backoff) khi lỗi mạng, timeout, 429, 5xx; không retry 400/401/403/404."""


def _api_message(exc: Exception) -> str:
    """Thông điệp lỗi của nhà cung cấp. Một số bên (vd. Gemini) để nó trong body dạng list."""
    body = getattr(exc, "body", None)
    if isinstance(body, list) and body:
        body = body[0]
    if isinstance(body, dict):
        inner = body.get("error", body)
        if isinstance(inner, dict) and inner.get("message"):
            return str(inner["message"])
        if isinstance(inner, str):
            return inner
    return str(getattr(exc, "message", "") or exc)


def _error_for(exc: Exception) -> AppError:
    """Ánh xạ exception của SDK sang AppError. Mã bắt đầu `LLM_` → HTTP 503 (api/errors.py)."""
    status = getattr(exc, "status_code", None)
    detail = {"error_type": type(exc).__name__}
    if status is not None:
        detail["status_code"] = status
    # Gemini trả 400 (không phải 401) khi key sai.
    key_rejected = (
        isinstance(exc, openai.BadRequestError) and "api key" in _api_message(exc).lower()
    )
    if key_rejected or isinstance(exc, openai.AuthenticationError | openai.PermissionDeniedError):
        return AppError(
            "LLM_AUTH_ERROR",
            "Dịch vụ AI từ chối kết nối (API key không hợp lệ hoặc không có quyền).",
            detail,
        )
    if isinstance(exc, openai.RateLimitError):
        return AppError(
            "LLM_RATE_LIMITED",
            "Dịch vụ AI đang quá tải hoặc đã hết hạn mức. Vui lòng thử lại sau ít phút.",
            detail,
        )
    if isinstance(exc, openai.APITimeoutError):
        return AppError("LLM_TIMEOUT", "Dịch vụ AI phản hồi quá lâu. Vui lòng thử lại.", detail)
    if isinstance(exc, openai.APIConnectionError):
        return AppError(
            "LLM_CONNECTION_ERROR",
            "Không kết nối được tới dịch vụ AI. Hãy kiểm tra mạng và thử lại.",
            detail,
        )
    if isinstance(exc, openai.NotFoundError | openai.BadRequestError):
        # Lỗi cấu hình/schema: giữ thông điệp của API (vd. trường schema bị từ chối) để sửa.
        # Không làm vậy với 401 vì thông điệp có thể chứa một phần API key.
        detail["reason"] = "provider_rejected_request"
        return AppError(
            "LLM_BAD_REQUEST",
            "Cấu hình dịch vụ AI chưa đúng (model không tồn tại hoặc không hỗ trợ yêu cầu này).",
            detail,
        )
    if isinstance(exc, openai.LengthFinishReasonError):
        return AppError(
            "LLM_OUTPUT_TRUNCATED",
            "Hợp đồng quá dài để phân tích trong một lần. Hãy thử lại với ít trang hơn.",
            detail,
        )
    if isinstance(exc, openai.ContentFilterFinishReasonError):
        return AppError("LLM_CONTENT_FILTERED", "Dịch vụ AI từ chối xử lý nội dung này.", detail)
    return AppError("LLM_API_ERROR", "Dịch vụ AI đang gặp sự cố. Vui lòng thử lại sau.", detail)


class OpenAIVisionClient:
    def __init__(
        self,
        *,
        api_key: str,
        model: str,
        timeout: float = DEFAULT_TIMEOUT_S,
        max_retries: int = DEFAULT_MAX_RETRIES,
        base_url: str | None = None,
        client=None,
    ):
        if not api_key or not model:
            raise AppError("VISION_NOT_CONFIGURED", "Chưa cấu hình API key/model Vision.")
        self.model = model
        self.provider = "openai"
        self.client = client or OpenAI(
            api_key=api_key, base_url=base_url, timeout=timeout, max_retries=max_retries
        )

    def complete(self, *, prompt, images=(), response_model, feedback=None):
        content = [{"type": "input_text", "text": prompt + ("\n" + feedback if feedback else "")}]
        for path in images:
            encoded = base64.b64encode(Path(path).read_bytes()).decode("ascii")
            content.append(
                {
                    "type": "input_image",
                    "image_url": f"data:image/jpeg;base64,{encoded}",
                    "detail": "high",
                }
            )
        try:
            http_attempt()
            client = (
                self.client.with_options(
                    timeout=timeout_seconds(
                        getattr(self.client.timeout, "read", self.client.timeout)
                    ),
                    max_retries=0,
                )
                if active_budget() and isinstance(self.client, OpenAI)
                else self.client
            )
            response = client.responses.parse(
                model=self.model,
                input=[{"role": "user", "content": content}],
                text_format=response_model,
                store=False,
            )
        except openai.OpenAIError as exc:
            error = _error_for(exc)
            log.warning(
                "LLM lỗi: %s (%s, status=%s, request_id=%s, model=%s, schema=%s)%s",
                error.code,
                type(exc).__name__,
                getattr(exc, "status_code", None),
                getattr(exc, "request_id", None),
                self.model,
                response_model.__name__,
                f" — {error.detail['api_message']}" if "api_message" in error.detail else "",
                extra={"code": error.code},
            )
            raise error from None
        record_usage(getattr(response, "usage", None))
        if response.output_parsed is None:
            log.warning(
                "LLM không trả output (model=%s, schema=%s)", self.model, response_model.__name__
            )
            raise AppError(
                "LLM_NO_OUTPUT", "Dịch vụ AI không trả dữ liệu. Hãy kiểm tra ảnh và thử lại."
            )
        return response.output_parsed
