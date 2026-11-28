"""Xuất báo cáo mẫu cho Trang chủ và /sample (Design.md §9.6, §15.1 X15).

Chạy pipeline thật trên hợp đồng giả `case02_deduction` (FixtureCatalog + LLM đã ghi sẵn,
không cần API key), lấy `Report` đúng dạng API và ghi ra
`frontend/src/content/sample-report.json`. Adapter của frontend chuyển sang View props lúc chạy.
Không viết tay con số: contract `Report` đổi thì chạy lại `make sample-report`.

Dùng: `cd backend && uv run python ../scripts/export_sample_report.py [case_id]`
"""

import json
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.contracts.session_api import DevAnalyzeRequest  # noqa: E402
from app.pipeline.fixtures import FixtureCatalog  # noqa: E402
from app.pipeline.orchestrator import Pipeline  # noqa: E402
from app.platform.knowledge.loader import load_knowledge  # noqa: E402
from app.platform.storage.sessions import SessionStore  # noqa: E402

PRIMARY, FALLBACK = "case02_deduction", "case10_app_daily_fraud"
OUT = ROOT / "frontend/src/content/sample-report.json"


def analyze(pipeline: Pipeline, case: str):
    return pipeline.dev_analyze(DevAnalyzeRequest(case_id=case)).report


def main() -> None:
    requested = sys.argv[1] if len(sys.argv) > 1 else None
    kb = load_knowledge(ROOT / "knowledge")
    with tempfile.TemporaryDirectory() as tmp, ThreadPoolExecutor(max_workers=2) as executor:
        pipeline = Pipeline(
            kb=kb,
            store=SessionStore(Path(tmp), 30),
            executor=executor,
            catalog=FixtureCatalog(ROOT / "backend/tests/fixtures/cases"),
        )
        case = requested or PRIMARY
        report = analyze(pipeline, case)
        # Design.md §9.6: cần ít nhất 2 finding để HeroPreview có nội dung.
        if requested is None and len(report.findings) < 2:
            print(f"{case}: chỉ có {len(report.findings)} finding, dùng {FALLBACK}")
            case, report = FALLBACK, analyze(pipeline, FALLBACK)

    data = {"case_id": case, "report": report.model_dump(mode="json")}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(
        f"Đã ghi {OUT.relative_to(ROOT)} từ {case}: verdict={report.verdict.value}, "
        f"{len(report.findings)} finding"
    )


if __name__ == "__main__":
    main()
