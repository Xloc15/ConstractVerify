"""Gemini native REST adapter. Credentials never enter prompts, URLs or logs."""

import base64
import json
import logging
import math
import random
import re
import time
from pathlib import Path
from uuid import uuid4

import httpx
from pydantic import ValidationError

from app.contracts.errors import AppError

from ..budget import http_attempt, record_usage, timeout_seconds


def _request_error(response):
    """Expose only local messages and HTTP status, never Google's raw error text."""
    try:
        error = response.json().get("error", {})
        message = str(error.get("message", "")).lower()
        reasons = {
            item.get("reason")
            for item in error.get("details", [])
            if isinstance(item, dict) and isinstance(item.get("reason"), str)
        }
    except (ValueError, TypeError, AttributeError):
        message, reasons = "", set()
    status = response.status_code
    detail = {"http_status": status}
    if status == 400 and "API_KEY_INVALID" in reasons:
        return AppError("VISION_AUTH_ERROR", "Gemini báo API key không hợp lệ (HTTP 400).", detail)
    if status == 400 and any(
        term in message for term in ("schema", "response_json", "responsejson")
    ):
        return AppError(
            "VISION_SCHEMA_REJECTED",
            "Gemini từ chối cấu trúc JSON yêu cầu (HTTP 400). Cần điều chỉnh provider; "
            "thay ảnh không giải quyết lỗi này.",
            detail,
        )
    if status == 400:
        return AppError(
            "VISION_INVALID_REQUEST",
            "Gemini từ chối tham số yêu cầu (HTTP 400). Cần kiểm tra cấu hình provider.",
            detail,
        )
    if status >= 500:
        return AppError(
            "VISION_API_ERROR",
            f"Dịch vụ Gemini đang lỗi (HTTP {status}). Hãy thử lại sau.",
            detail,
        )
    return AppError("VISION_API_ERROR", f"Gemini từ chối yêu cầu (HTTP {status}).", detail)


def generation_schema(response_model):
    """Keep JSON shape/types/enums; enforce rich value constraints locally.

    Gemini rejects the full extraction schema as exceeding its serving state budget.
    Do not mutate the Pydantic model or remove properties/required/refs/unions.
    """
    omit = {
        "title",
        "description",
        "examples",
        "default",
        "format",
        "pattern",
        "minimum",
        "maximum",
        "exclusiveMinimum",
        "exclusiveMaximum",
        "multipleOf",
        "minLength",
        "maxLength",
        "minItems",
        "maxItems",
        "minProperties",
        "maxProperties",
    }

    def simplify(node):
        if isinstance(node, list):
            return [simplify(item) for item in node]
        if not isinstance(node, dict):
            return node
        result = {}
        for key, value in node.items():
            if key in omit:
                continue
            if key in {"properties", "$defs"}:
                # Names in these maps are user fields, not schema keywords.
                result[key] = {name: simplify(schema) for name, schema in value.items()}
            else:
                result[key] = simplify(value)
        return result

    return simplify(response_model.model_json_schema())


class GeminiClient:
    """Same typed complete() port for extraction and text-only analysis."""

    compact_extraction = True

    def __init__(
        self, *, api_key: str, model: str, timeout: float = 60, client=None, max_retries: int = 1
    ):
        if not api_key or not model:
            raise AppError("VISION_NOT_CONFIGURED", "Chưa cấu hình GEMINI_API_KEY/model Gemini.")
        if not re.fullmatch(r"[A-Za-z0-9._-]+", model):
            raise AppError("VISION_NOT_CONFIGURED", "Tên model Gemini không hợp lệ.")
        if not math.isfinite(timeout) or not 1 <= timeout <= 120:
            raise AppError(
                "VISION_NOT_CONFIGURED", "Thời gian chờ Vision phải trong khoảng 1–120 giây."
            )
        self.max_retries = min(max_retries, 1)
        self.model = model
        self._api_key = api_key
        self.timeout = timeout
        self._client = client

    def complete(self, *, prompt, response_model, images=(), feedback=None):
        parts = [{"text": prompt + ("\n" + feedback if feedback else "")}]
        for image in images:
            path = Path(image)
            mime = "image/png" if path.suffix.lower() == ".png" else "image/jpeg"
            parts.append(
                {
                    "inlineData": {
                        "mimeType": mime,
                        "data": base64.b64encode(path.read_bytes()).decode("ascii"),
                    }
                }
            )
        body = {
            "contents": [{"role": "user", "parts": parts}],
            "generationConfig": {
                "responseMimeType": "application/json",
                "responseJsonSchema": generation_schema(response_model),
                "maxOutputTokens": 16384,
            },
        }
        # Inline image requests must stay below the provider's 20 MB limit.
        if len(json.dumps(body).encode("utf-8")) >= 20_000_000:
            raise AppError(
                "VISION_REQUEST_TOO_LARGE",
                "Ảnh sau xử lý quá lớn. Hãy chia hồ sơ thành ít trang hơn.",
            )
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}:generateContent"
        )
        headers = {"x-goog-api-key": self._api_key}
        started = time.monotonic()
        request_bytes = len(json.dumps(body).encode("utf-8"))
        try:
            if self._client is not None:
                response = self._send_with_schema_fallback(self._client, url, headers, body)
            else:
                with httpx.Client(follow_redirects=False) as client:
                    response = self._send_with_schema_fallback(client, url, headers, body)
        except httpx.TimeoutException as exc:
            # Log metadata only. A timeout does not prove the request was not billed.
            kind = type(exc).__name__
            elapsed_ms = int((time.monotonic() - started) * 1000)
            detail = {"timeout_kind": kind, "elapsed_ms": elapsed_ms}
            logging.getLogger(__name__).warning(
                "gemini_timeout kind=%s elapsed_ms=%d images=%d request_bytes=%d",
                kind,
                elapsed_ms,
                len(images),
                request_bytes,
            )
            raise AppError(
                "VISION_TIMEOUT", "Gemini phản hồi quá thời gian chờ. Hãy thử lại sau.", detail
            ) from None
        except httpx.RequestError:
            raise AppError("VISION_API_ERROR", "Không kết nối được Gemini. Hãy thử lại.") from None
        if response.status_code == 429:
            raise AppError(
                "VISION_RATE_LIMIT",
                "Gemini đã hết quota hoặc quá nhiều yêu cầu. Hãy kiểm tra AI Studio.",
            )
        if response.status_code in {401, 403}:
            raise AppError("VISION_AUTH_ERROR", "Gemini từ chối API key hoặc quyền truy cập model.")
        if response.status_code == 404:
            raise AppError("VISION_MODEL_UNAVAILABLE", "Không tìm thấy model Gemini đã cấu hình.")
        if response.status_code != 200:
            raise _request_error(response)
        try:
            payload = response.json()
            record_usage(payload.get("usageMetadata"))
            candidates = payload.get("candidates") or []
            candidate = candidates[0] if candidates else {}
            text = "".join(
                p.get("text", "")
                for p in candidate.get("content", {}).get("parts", [])
                if not p.get("thought")
            )
        except (ValueError, TypeError, AttributeError, KeyError, IndexError):
            raise AppError("VISION_NO_OUTPUT", "Gemini trả phản hồi không hợp lệ.") from None
        reason = candidate.get("finishReason")
        feedback_data = payload.get("promptFeedback")
        block = feedback_data.get("blockReason") if isinstance(feedback_data, dict) else None
        reason = reason if isinstance(reason, str) else "UNKNOWN"
        if reason != "STOP" or not text.strip():
            allowed = {
                "STOP",
                "MAX_TOKENS",
                "RECITATION",
                "SAFETY",
                "BLOCKLIST",
                "PROHIBITED_CONTENT",
                "SPII",
                "OTHER",
                "MALFORMED_RESPONSE",
            }
            detail = {
                "trace_id": uuid4().hex[:12],
                "finish_reason": reason if reason in allowed else "UNKNOWN",
                "prompt_blocked": bool(block),
                "text_chars": len(text),
            }
            logging.getLogger(__name__).warning("gemini_output_failed %s", json.dumps(detail))
            if reason == "RECITATION":
                raise AppError(
                    "VISION_RECITATION",
                    "Gemini đã dừng vì giới hạn sao chép nội dung. Không có kết quả để xác nhận.",
                    detail,
                )
            if block or reason in {"SAFETY", "BLOCKLIST", "PROHIBITED_CONTENT", "SPII"}:
                raise AppError(
                    "VISION_CONTENT_BLOCKED",
                    "Gemini không cho phép xử lý nội dung này. Chưa có kết quả phân tích.",
                    detail,
                )
        if reason == "MAX_TOKENS":
            raise AppError(
                "VISION_OUTPUT_LIMIT",
                "Gemini trả dữ liệu chưa đủ do giới hạn đầu ra. Hãy thử hồ sơ ít trang hơn.",
            )
        if candidate.get("finishReason") != "STOP" or not text.strip():
            raise AppError(
                "VISION_NO_OUTPUT", "Gemini không trả nội dung đầu ra hợp lệ. Hãy thử lại.", detail
            )
        # ValidationError deliberately reaches the existing extraction repair loop.
        try:
            return response_model.model_validate_json(text)
        except ValidationError as exc:
            # In-memory repair context for this call only; never log or persist it.
            exc.llm_output = text
            raise

    def _send_with_schema_fallback(self, client, url, headers, body):
        response = self._send(client, url, headers, body)
        # A valid but overly complex constraint is a provider limitation. Keep the
        # exact requested structure in the prompt, use JSON mode, and still run
        # the full local Pydantic/evidence validation. Only one fallback request.
        if response.status_code != 400:
            return response
        try:
            message = str(response.json().get("error", {}).get("message", "")).lower()
        except (ValueError, TypeError, AttributeError):
            return response
        if "too many states" not in message and "schema is too complex" not in message:
            return response
        fallback = json.loads(json.dumps(body))
        schema = fallback["generationConfig"].pop("responseJsonSchema")
        fallback["contents"][0]["parts"][0]["text"] += (
            "\nReturn one JSON object matching this schema. No markdown. "
            "Include all required fields; do not invent missing values.\n"
            + json.dumps(schema, ensure_ascii=False)
        )
        if len(json.dumps(fallback).encode("utf-8")) >= 20_000_000:
            raise AppError("VISION_REQUEST_TOO_LARGE", "Yêu cầu đọc ảnh quá lớn.")
        http_attempt()
        return client.post(
            url, headers=headers, json=fallback, timeout=timeout_seconds(self.timeout)
        )

    def _send(self, client, url, headers, body):
        # At most one retry, only after an explicit temporary service failure.
        # No model/vendor fallback and no retry for quota/auth/schema/timeout errors.
        http_attempt()
        response = client.post(
            url, headers=headers, json=body, timeout=timeout_seconds(self.timeout)
        )
        if self.max_retries and response.status_code in {502, 503, 504}:
            delay = 1.0 + random.uniform(0, 0.25)
            try:
                retry_after = float(response.headers.get("Retry-After", "0"))
            except ValueError:
                # HTTP-date or malformed advice: leave the retry to the user.
                return response
            if retry_after > 3:
                return response
            time.sleep(max(delay, retry_after))
            http_attempt()
            response = client.post(
                url, headers=headers, json=body, timeout=timeout_seconds(self.timeout)
            )
        return response
