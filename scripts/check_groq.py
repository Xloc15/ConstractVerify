"""Explicit Groq text-only smoke check; one request, no contract or key in output."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

import _dotenv

_dotenv.load()

from app.config import Settings
from app.contracts.errors import AppError
from app.modules.clause_analysis.service import ClauseAnalysisOutput
from app.platform.llm.providers.build import build_client, parse_chain
from pydantic import ValidationError


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    settings = Settings()
    entries = [
        e
        for e in parse_chain("text", settings.text_llm, settings.llm_env)
        if e.provider == "groq"
    ]
    if len(entries) != 1:
        print("Chưa cấu hình đúng một model Groq trong TEXT_LLM của .env.")
        return 1
    if entries[0].missing():
        print("Chưa có GROQ_API_KEY. Điền key vào .env, không điền vào .env.example.")
        return 1
    try:
        client = build_client(entries[0], timeout=30, max_retries=0)
        result = client.complete(
            prompt="Kiểm tra kết nối, không có hợp đồng. Trả JSON với findings là danh sách rỗng.",
            images=[],
            response_model=ClauseAnalysisOutput,
        )
        if result.findings:
            print("Groq đã trả JSON nhưng không đúng yêu cầu kiểm thử.")
            return 1
    except AppError as exc:
        print(
            f"Groq chưa dùng được: {exc.code}. Kiểm tra key, quyền model và quota trong Groq Console."
        )
        return 1
    except ValidationError:
        print("Groq đã phản hồi nhưng JSON chưa đạt schema của project.")
        return 1
    except Exception as exc:  # noqa: BLE001 - do not expose SDK response/configuration
        print(f"Kiểm tra không hoàn tất: {type(exc).__name__}.")
        return 1
    print(
        "OK: Groq text kết nối và trả đúng schema. Khởi động lại backend để nạp key mới."
    )
    print(
        "Đây là kiểm tra nhỏ; chưa chứng minh quota đủ cho hợp đồng dài hoặc độ chính xác pháp lý."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
