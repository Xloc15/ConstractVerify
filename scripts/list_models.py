"""Liệt kê model mà mỗi API key trong .env được phép dùng, để chép vào VISION_LLM / TEXT_LLM.

Chạy: `python scripts/list_models.py` hoặc `make llm-models` (tự đọc .env).
Không tốn lượt gọi model, chỉ gọi endpoint danh sách model. Không in API key.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

import _dotenv  # noqa: E402

_dotenv.load()  # chạy thẳng bằng python cũng đọc được .env

import openai  # noqa: E402
from openai import OpenAI  # noqa: E402

from app.config import Settings  # noqa: E402
from app.platform.llm.providers.openai import _error_for  # noqa: E402
from app.platform.llm.providers.presets import PRESETS  # noqa: E402

ROLE_PREFIXES = ("VISION_", "TEXT_")


def _providers(env: dict) -> list[tuple[str, str, str, str | None]]:
    """[(tên hiển thị, bên, key, base_url)] cho mọi <TÊN>_API_KEY có giá trị."""
    out = []
    for name, key in sorted(env.items()):
        if not name.endswith("_API_KEY") or not key.strip():
            continue
        provider = name.removesuffix("_API_KEY")
        role = next((p for p in ROLE_PREFIXES if provider.startswith(p)), "")
        base = provider.removeprefix(role).lower()
        preset = PRESETS.get(base)
        base_url = env.get(f"{provider}_BASE_URL") or env.get(f"{base.upper()}_BASE_URL")
        if not base_url and preset is None:
            continue  # bên lạ không có BASE_URL: không biết hỏi ở đâu
        label = f"{base} ({name})" if role else base
        out.append((label, base, key.strip(), base_url or (preset.base_url if preset else None)))
    return out


def _image_support(model) -> str:
    """OpenRouter trả kèm loại đầu vào; các bên khác không có thông tin này."""
    arch = (getattr(model, "model_extra", None) or {}).get("architecture") or {}
    modalities = arch.get("input_modalities") or []
    return "  [đọc được ảnh]" if "image" in modalities else ""


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    providers = _providers(Settings().llm_env)
    if not providers:
        print("Chưa có API key nào trong .env (vd. GEMINI_API_KEY=..., GROQ_API_KEY=...).")
        return 1
    for label, base, key, base_url in providers:
        print(f"\n── {label}")
        try:
            models = list(OpenAI(api_key=key, base_url=base_url, max_retries=0).models.list())
        except openai.OpenAIError as exc:
            error = _error_for(exc)
            print(f"   [LỖI] {error.code}: {error.message_vi}")
            continue
        if base == "openrouter":
            total = len(models)
            models = [m for m in models if m.id.endswith(":free")]
            print(f"   (chỉ hiện {len(models)} model miễn phí ':free' trên tổng {total})")
        for model in sorted(models, key=lambda m: m.id):
            model_id = model.id.removeprefix("models/")
            print(f"   {base}:{model_id}{_image_support(model)}")
    print(
        "\nChép nguyên dòng 'bên:model' vào VISION_LLM / TEXT_LLM trong .env, "
        "cách nhau bằng dấu phẩy.\nVISION_LLM cần model đọc được ảnh — chạy `make llm-check` để "
        "kiểm tra."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
