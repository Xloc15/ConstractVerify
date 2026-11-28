"""Kiểm tra cấu hình LLM thật: gọi mỗi model một request nhỏ với structured output.

Chạy: `make llm-check` (đọc biến từ .env). Không in API key.
Thoát mã 0 nếu mọi model trả lời đúng schema, 1 nếu thiếu cấu hình hoặc lỗi.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from pydantic import BaseModel  # noqa: E402

from app.config import Settings  # noqa: E402
from app.contracts.errors import AppError  # noqa: E402
from app.platform.llm.providers.openai import OpenAIVisionClient  # noqa: E402


class Ping(BaseModel):
    answer: str


def main() -> int:
    settings = Settings()
    print(f"LLM_PROVIDER={settings.llm_provider}  EXTRACTION_MODE={settings.extraction_mode}")
    if settings.llm_provider != "real" or settings.extraction_mode != "real":
        print("Lưu ý: backend chỉ gọi LLM thật khi LLM_PROVIDER=real và EXTRACTION_MODE=real.")
    print(f"API key: {'có' if settings.llm_api_key else 'THIẾU'}")
    models = {"vision (LLM #1)": settings.vision_model, "text (LLM #2, #3)": settings.text_model}
    ok = True
    for role, model in models.items():
        try:
            client = OpenAIVisionClient(
                api_key=settings.llm_api_key,
                model=model,
                timeout=settings.llm_timeout_s,
                max_retries=0,
            )
            result = client.complete(
                prompt='Trả lời đúng một từ "ok" trong trường answer.',
                images=[],
                response_model=Ping,
            )
            print(f"[OK]   {role}: model={model} → {result.answer!r}")
        except AppError as exc:
            ok = False
            print(f"[LỖI]  {role}: model={model or '(trống)'} → {exc.code}: {exc.message_vi}")
            if exc.detail:
                print(f"       {exc.detail}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
