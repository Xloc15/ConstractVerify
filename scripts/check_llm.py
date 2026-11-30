"""Kiểm tra từng LLM trong chuỗi VISION_LLM / TEXT_LLM trước khi chạy hệ thống.

Chạy: `python scripts/check_llm.py` hoặc `make llm-check` (tự đọc .env). Không in API key.

Với mỗi mục "nhà_cung_cấp:model":
1. Kết nối: một request rất nhỏ (mục vision gửi kèm một ảnh nhỏ để chắc model đọc được ảnh).
2. Schema: gửi đúng schema structured output mà module dùng
   (vision: VisionExtraction; text: ClauseAnalysisOutput, HeadlineOutput).
   Không có hợp đồng thật nên output có thể sai nội dung; chỉ kiểm tra bên đó có trả JSON
   parse được hay không.

Mỗi lần chạy tốn 2–3 request cho mỗi mục (trừ vào hạn mức key miễn phí).
Thoát mã 0 nếu mỗi nhóm có ít nhất một mục chạy được, 1 nếu không.
"""

import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

import _dotenv  # noqa: E402

_dotenv.load()  # chạy thẳng bằng python cũng đọc được .env

from PIL import Image  # noqa: E402
from pydantic import BaseModel, ValidationError  # noqa: E402

from app.config import Settings  # noqa: E402
from app.contracts.errors import AppError  # noqa: E402
from app.modules.clause_analysis.service import ClauseAnalysisOutput  # noqa: E402
from app.modules.explain.service import HeadlineOutput  # noqa: E402
from app.modules.extraction.raw_schema import VisionExtraction  # noqa: E402
from app.platform.llm.providers.build import build_client, parse_chain  # noqa: E402

ROLES = {
    "vision": ("VISION_LLM", "module extraction (LLM #1 – đọc ảnh)", [VisionExtraction]),
    "text": (
        "TEXT_LLM",
        "module clause_analysis + explain (LLM #2, #3)",
        [ClauseAnalysisOutput, HeadlineOutput],
    ),
}

SCHEMA_PROMPT = (
    "Đây là lần gọi kiểm tra kết nối, không có hợp đồng nào. "
    "Hãy trả về một đối tượng hợp lệ theo schema với giá trị tối thiểu "
    "(danh sách rỗng nếu được phép, chuỗi ngắn, số 0)."
)


class Ping(BaseModel):
    answer: str


def _err(exc: AppError) -> str:
    extra = exc.detail.get("api_message") or exc.detail.get("missing") or ""
    return f"{exc.code}: {exc.message_vi}" + (f" ({extra})" if extra else "")


def check_entry(entry, settings, schemas, image: str | None) -> bool:
    print(f"   • {entry.label}")
    try:
        client = build_client(entry, timeout=settings.llm_timeout_s, max_retries=0)
    except AppError as exc:
        print(f"       [THIẾU] {_err(exc)}")
        return False
    try:
        result = client.complete(
            prompt='Trả lời đúng một từ "ok" trong trường answer.',
            images=[image] if image else [],
            response_model=Ping,
        )
        print(f"       [OK]   kết nối{' + đọc ảnh' if image else ''} → {result.answer!r}")
    except AppError as exc:
        print(f"       [LỖI]  kết nối → {_err(exc)}")
        return False
    except ValidationError:
        print("       [OK]   kết nối (trả lời không đúng định dạng, vẫn chạy được)")
    ok = True
    for schema in schemas:
        try:
            client.complete(prompt=SCHEMA_PROMPT, images=[], response_model=schema)
            print(f"       [OK]   schema {schema.__name__}")
        except ValidationError:
            print(f"       [CHÚ Ý] schema {schema.__name__}: JSON trả về chưa khớp schema")
            print("               (khi chạy thật sẽ thử lại 1 lần, rồi chuyển bên khác)")
        except AppError as exc:
            ok = False
            print(f"       [LỖI]  schema {schema.__name__} → {_err(exc)}")
    return ok


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):  # console Windows mặc định không in được tiếng Việt
        sys.stdout.reconfigure(encoding="utf-8")
    settings = Settings()
    print(f"LLM_PROVIDER={settings.llm_provider}  EXTRACTION_MODE={settings.extraction_mode}")
    if settings.llm_provider != "real" or settings.extraction_mode != "real":
        print("Lưu ý: backend chỉ gọi LLM thật khi LLM_PROVIDER=real và EXTRACTION_MODE=real.")

    all_ok = True
    with tempfile.TemporaryDirectory() as tmp:
        image = str(Path(tmp) / "check.jpg")
        Image.new("RGB", (64, 64), "white").save(image, "JPEG")
        for role, (env_name, desc, schemas) in ROLES.items():
            spec = getattr(settings, f"{role}_llm")
            entries = parse_chain(role, spec, settings.llm_env)
            print(f"\n── {env_name}: {desc}")
            if not entries:
                print(f"   [THIẾU] chưa khai báo {env_name} trong .env")
                all_ok = False
                continue
            working = [
                e.label
                for e in entries
                if check_entry(e, settings, schemas, image if role == "vision" else None)
            ]
            if working:
                print(f"   → Dùng được {len(working)}/{len(entries)}: {', '.join(working)}")
            else:
                print("   → KHÔNG có mục nào dùng được")
                all_ok = False

    print("\nKết quả:", "ĐẠT" if all_ok else "CÓ LỖI")
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())
