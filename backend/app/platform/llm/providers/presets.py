"""Bảng nhà cung cấp LLM mà hệ thống biết sẵn.

`api`:
- "responses": OpenAI Responses API (`OpenAIVisionClient`), chỉ dùng cho OpenAI.
- "chat": Chat Completions tương thích OpenAI (`ChatCompletionsClient`), dùng cho các bên khác.

`json_mode` (cách ép LLM trả JSON đúng schema, chỉ áp dụng cho api="chat"):
- "schema": response_format json_schema strict — tốt nhất, nếu bên đó hỗ trợ.
- "json":   response_format json_object + schema đặt trong prompt (mặc định, hợp với đa số).
- "prompt": chỉ đặt schema trong prompt (bên không hỗ trợ response_format).
Mọi chế độ đều validate lại bằng Pydantic.

Ghi đè trong .env: `<TÊN>_BASE_URL`, `<TÊN>_JSON_MODE`. Nhà cung cấp không có trong bảng vẫn
dùng được nếu có endpoint tương thích OpenAI: đặt `<TÊN>_API_KEY` và `<TÊN>_BASE_URL`.
Chạy `make llm-check` để biết từng bên có nhận cấu hình hay không.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Preset:
    api: str
    base_url: str | None
    json_mode: str


PRESETS: dict[str, Preset] = {
    "gemini_native": Preset("native", None, "schema"),
    "openai": Preset("responses", None, "schema"),
    "gemini": Preset("chat", "https://generativelanguage.googleapis.com/v1beta/openai/", "json"),
    "groq": Preset("chat", "https://api.groq.com/openai/v1", "json"),
    "openrouter": Preset("chat", "https://openrouter.ai/api/v1", "json"),
    "mistral": Preset("chat", "https://api.mistral.ai/v1", "json"),
    "anthropic": Preset("chat", "https://api.anthropic.com/v1/", "prompt"),
    "deepseek": Preset("chat", "https://api.deepseek.com", "json"),
    # Cổng trung gian bán lại model GPT; model: gpt-6.2-sol, gpt-6.2-astra, gpt-6-luna.
    "fosta": Preset("chat", "https://codex.fosta.app/v1", "json"),
}

JSON_MODES = ("schema", "json", "prompt")
