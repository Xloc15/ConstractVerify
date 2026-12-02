"""Dựng LLM client từ cấu hình .env.

Mỗi nhóm module có một chuỗi "nhà_cung_cấp:model" theo thứ tự ưu tiên, vd.
    VISION_LLM=gemini:<model>, openrouter:<model>:free, groq:<model>
Key/base URL tra theo tên nhà cung cấp, ưu tiên bản riêng của nhóm:
    VISION_GEMINI_API_KEY  >  GEMINI_API_KEY
"""

from dataclasses import dataclass

from app.contracts.errors import AppError

from .chat_compatible import ChatCompletionsClient
from .gemini import GeminiClient
from .openai import DEFAULT_MAX_RETRIES, DEFAULT_TIMEOUT_S, OpenAIVisionClient
from .presets import PRESETS


@dataclass(frozen=True)
class LLMEntry:
    role: str
    """"vision" hoặc "text"."""
    provider: str
    model: str
    api_key: str = ""
    base_url: str = ""
    json_mode: str = ""
    timeout_s: float | None = None
    """`<BÊN>_TIMEOUT_S`: thời gian chờ riêng cho bên chậm (vd. cổng trung gian); None = chung."""
    max_tokens: int | None = None
    """`<BÊN>_MAX_TOKENS`: độ dài trả lời tối đa, cho bên có mặc định quá thấp (vd. Groq 2048)."""

    @property
    def label(self) -> str:
        return f"{self.provider}:{self.model}"

    def missing(self) -> list[str]:
        """Tên biến .env còn thiếu (rỗng = đủ)."""
        name = self.provider.upper()
        out = []
        if not self.model:
            out.append(f"model (viết dạng {self.provider}:<tên model>)")
        if not self.api_key:
            out.append(f"{name}_API_KEY")
        if self.provider not in PRESETS and not self.base_url:
            out.append(f"{name}_BASE_URL (nhà cung cấp lạ, cần địa chỉ endpoint)")
        return out


def _lookup(env: dict, role: str, provider: str, suffix: str) -> str:
    name = provider.upper().replace("-", "_")
    value = env.get(f"{role.upper()}_{name}_{suffix}") or env.get(f"{name}_{suffix}")
    if not value and provider == "gemini_native":
        value = env.get(f"{role.upper()}_GEMINI_{suffix}") or env.get(f"GEMINI_{suffix}")
    return (value or "").strip()


def parse_chain(role: str, spec: str, env: dict) -> list[LLMEntry]:
    """ "gemini:m1, groq:m2" → [LLMEntry…]. Model có thể chứa ':' (vd. OpenRouter ':free')."""
    entries = []
    for item in spec.split(","):
        item = item.strip()
        if not item:
            continue
        provider, _, model = item.partition(":")
        provider = provider.strip().lower()
        timeout = _lookup(env, role, provider, "TIMEOUT_S")
        try:
            timeout_s = float(timeout) if timeout else None
        except ValueError:
            timeout_s = None
        max_tokens = _lookup(env, role, provider, "MAX_TOKENS")
        entries.append(
            LLMEntry(
                role=role,
                provider=provider,
                model=model.strip(),
                api_key=_lookup(env, role, provider, "API_KEY"),
                base_url=_lookup(env, role, provider, "BASE_URL"),
                json_mode=_lookup(env, role, provider, "JSON_MODE").lower(),
                timeout_s=timeout_s,
                max_tokens=int(max_tokens) if max_tokens.isdigit() else None,
            )
        )
    return entries


def build_client(
    entry: LLMEntry,
    *,
    timeout: float = DEFAULT_TIMEOUT_S,
    max_retries: int = DEFAULT_MAX_RETRIES,
):
    """Một client cho một mục trong chuỗi; thiếu cấu hình → AppError."""
    code = "VISION_NOT_CONFIGURED" if entry.role == "vision" else "LLM_NOT_CONFIGURED"
    missing = entry.missing()
    if missing:
        raise AppError(code, f"{entry.label}: thiếu {', '.join(missing)}.", {"missing": missing})
    timeout = entry.timeout_s or timeout
    preset = PRESETS.get(entry.provider)
    if preset is not None and preset.api == "native":
        client = GeminiClient(
            api_key=entry.api_key, model=entry.model, timeout=timeout, max_retries=max_retries
        )
    elif preset is not None and preset.api == "responses":
        client = OpenAIVisionClient(
            api_key=entry.api_key,
            model=entry.model,
            timeout=timeout,
            max_retries=max_retries,
            base_url=entry.base_url or None,
        )
    else:
        client = ChatCompletionsClient(
            api_key=entry.api_key,
            model=entry.model,
            base_url=entry.base_url or (preset.base_url if preset else None),
            json_mode=entry.json_mode or (preset.json_mode if preset else "json"),
            provider=entry.provider,
            timeout=timeout,
            max_retries=max_retries,
            max_tokens=entry.max_tokens,
            not_configured_code=code,
        )
    client.label = entry.label
    return client
