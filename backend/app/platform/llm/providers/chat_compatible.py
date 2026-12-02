"""Client cho mọi endpoint Chat Completions tương thích OpenAI (Gemini, Claude, OpenRouter…).

Cùng interface `LLMClient` với `OpenAIVisionClient`, nên module không biết đang dùng bên nào.
Không log prompt, ảnh, response hay API key.
"""

import base64
import json
import logging
import re
from pathlib import Path

import openai
from openai import OpenAI
from pydantic import ValidationError

from app.contracts.errors import AppError

from ..budget import active_budget, http_attempt, record_usage, timeout_seconds
from .openai import DEFAULT_MAX_RETRIES, DEFAULT_TIMEOUT_S, _error_for
from .presets import JSON_MODES

log = logging.getLogger(__name__)

_FENCE = re.compile(r"^\s*```(?:json)?\s*(.*?)\s*```\s*$", re.DOTALL)


def _strip_titles(node):
    """Bỏ "title" (pydantic tự sinh, trùng tên trường) để giảm token — key free có hạn mức nhỏ."""
    if isinstance(node, dict):
        return {
            k: _strip_titles(v)
            for k, v in node.items()
            if not (k == "title" and isinstance(v, str))
        }
    if isinstance(node, list):
        return [_strip_titles(v) for v in node]
    return node


def _schema_instruction(response_model) -> str:
    schema = json.dumps(
        _strip_titles(response_model.model_json_schema()),
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return (
        "\n\nCHỈ trả về MỘT JSON object hợp lệ theo JSON Schema dưới đây, "
        "không kèm giải thích hay markdown:\n" + schema
    )


def _extract_json(text: str) -> str:
    match = _FENCE.match(text)
    if match:
        return match.group(1)
    start, end = text.find("{"), text.rfind("}")
    return text[start : end + 1] if start != -1 and end > start else text


class ChatCompletionsClient:
    def __init__(
        self,
        *,
        api_key: str,
        model: str,
        base_url: str | None,
        json_mode: str = "json",
        provider: str = "custom",
        timeout: float = DEFAULT_TIMEOUT_S,
        max_retries: int = DEFAULT_MAX_RETRIES,
        max_tokens: int | None = None,
        not_configured_code: str = "LLM_NOT_CONFIGURED",
        client=None,
    ):
        if not api_key or not model or not base_url:
            raise AppError(not_configured_code, "Chưa cấu hình đủ API key/model/base URL cho LLM.")
        if json_mode not in JSON_MODES:
            raise AppError(
                not_configured_code, f"JSON_MODE không hợp lệ: {json_mode} (chọn {JSON_MODES})."
            )
        self.model = model
        self.provider = provider
        self.json_mode = json_mode
        self.max_tokens = max_tokens
        self.client = client or OpenAI(
            api_key=api_key, base_url=base_url, timeout=timeout, max_retries=max_retries
        )

    def _messages(self, prompt: str, images) -> list[dict]:
        content: list[dict] = [{"type": "text", "text": prompt}]
        for path in images:
            encoded = base64.b64encode(Path(path).read_bytes()).decode("ascii")
            content.append(
                {
                    "type": "image_url",
                    "image_url": {"url": f"data:image/jpeg;base64,{encoded}", "detail": "high"},
                }
            )
        return [{"role": "user", "content": content}]

    def _call(self, prompt, images, response_model):
        http_attempt()
        client = (
            self.client.with_options(
                timeout=timeout_seconds(getattr(self.client.timeout, "read", self.client.timeout)),
                max_retries=0,
            )
            if active_budget() and isinstance(self.client, OpenAI)
            else self.client
        )
        kwargs = {"max_tokens": self.max_tokens} if self.max_tokens else {}
        if self.json_mode == "schema":
            completion = client.chat.completions.parse(
                model=self.model,
                messages=self._messages(prompt, images),
                response_format=response_model,
                **kwargs,
            )
            record_usage(getattr(completion, "usage", None))
            message = completion.choices[0].message
            if message.parsed is None:
                return None
            return message.parsed
        if self.json_mode == "json":
            kwargs["response_format"] = {"type": "json_object"}
        completion = client.chat.completions.create(
            model=self.model,
            messages=self._messages(prompt + _schema_instruction(response_model), images),
            **kwargs,
        )
        record_usage(getattr(completion, "usage", None))
        choice = completion.choices[0]
        if choice.finish_reason == "length":
            raise AppError(
                "LLM_OUTPUT_TRUNCATED",
                "Hợp đồng quá dài để phân tích trong một lần. Hãy thử lại với ít trang hơn.",
                {"error_type": "finish_reason_length"},
            )
        if choice.finish_reason != "stop":
            raise AppError("LLM_NO_OUTPUT", "Dịch vụ AI không trả kết quả hoàn chỉnh.")
        text = choice.message.content
        if not text:
            return None
        # JSON hỏng hoặc sai schema → pydantic.ValidationError, module tự retry kèm feedback.
        try:
            return response_model.model_validate_json(_extract_json(text))
        except ValidationError as exc:
            exc.llm_output = _extract_json(text)
            raise

    def complete(self, *, prompt, images=(), response_model, feedback=None):
        full_prompt = prompt + ("\n" + feedback if feedback else "")
        try:
            result = self._call(full_prompt, images, response_model)
        except openai.OpenAIError as exc:
            error = _error_for(exc)
            log.warning(
                "LLM lỗi: %s (%s, status=%s, provider=%s, model=%s, schema=%s)%s",
                error.code,
                type(exc).__name__,
                getattr(exc, "status_code", None),
                self.provider,
                self.model,
                response_model.__name__,
                f" — {error.detail['api_message']}" if "api_message" in error.detail else "",
                extra={"code": error.code},
            )
            raise error from None
        if result is None:
            log.warning(
                "LLM không trả output (provider=%s, model=%s, schema=%s)",
                self.provider,
                self.model,
                response_model.__name__,
            )
            raise AppError(
                "LLM_NO_OUTPUT", "Dịch vụ AI không trả dữ liệu. Hãy kiểm tra ảnh và thử lại."
            )
        return result
