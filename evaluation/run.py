"""Đánh giá phần phân tích (Lộc): kết luận, recall bẫy, báo oan, grounding (NFR-2, Rule.md).

Chạy mọi case có `expected_analysis.json` qua `Pipeline.dev_analyze` (cùng đường với /api/dev),
so với đáp án viết tay rồi tổng hợp:

- verdict_accuracy: tỉ lệ case đúng kết luận.
- trap_recall: bẫy có hiệu lực mong đợi (không bị hạ mức) mà hệ thống tìm thấy.
- false_alarm_rate (báo oan): bẫy có hiệu lực hệ thống báo nhưng đáp án không có.
- downgrade_match: tập bẫy bị hạ xuống "chưa đủ căn cứ" khớp đáp án.
- grounding_rate: phát hiện từ nhánh điều khoản có câu trích khớp văn bản (không bị
  clause_not_found / quote_not_substring / negation_changed).
- exact_match: case khớp mọi trường của expected (cùng tiêu chí với test tích hợp).

Giới hạn: nhánh điều khoản dùng response LLM đã ghi sẵn trong fixture (llm/clause_analysis.json),
nên số liệu đo phần code tất định cộng với các response đó, chưa phải LLM chạy trực tiếp.

    backend/.venv/Scripts/python evaluation/run.py
"""

import argparse
import json
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
# ruff: noqa: E402
from app.contracts.enums import FindingType, ValidationErrorCode
from app.contracts.session_api import DevAnalyzeRequest
from app.pipeline.fixtures import FixtureCatalog
from app.pipeline.orchestrator import Pipeline
from app.platform.knowledge.loader import load_knowledge
from app.platform.storage.sessions import SessionStore

GROUNDING_ERRORS = {
    ValidationErrorCode.CLAUSE_NOT_FOUND,
    ValidationErrorCode.QUOTE_NOT_SUBSTRING,
    ValidationErrorCode.NEGATION_CHANGED,
}


def ratio(num: int, den: int) -> float | None:
    return round(num / den, 4) if den else None


def evaluate_case(pipeline: Pipeline, case_id: str) -> dict:
    result = pipeline.dev_analyze(DevAnalyzeRequest(case_id=case_id))
    expected = result.expected or {}
    findings = result.aggregated.findings
    effective = {
        f.trap_code
        for f in findings
        if f.trap_code and f.type is not FindingType.INSUFFICIENT_BASIS
    }
    downgraded = {f.trap_code for f in findings if f.trap_code and f.original_type}
    want_downgraded = set(expected.get("downgraded_trap_codes", []))
    want_effective = set(expected.get("finding_trap_codes", [])) - want_downgraded
    clause = [f for f in findings if "clause_analysis" in f.sources]
    grounded = [f for f in clause if not GROUNDING_ERRORS & set(f.validation_errors)]
    return {
        "case": case_id,
        "verdict": result.aggregated.verdict.value,
        "expected_verdict": expected.get("verdict"),
        "verdict_ok": result.aggregated.verdict.value == expected.get("verdict"),
        "expected_traps": sorted(want_effective),
        "found_traps": sorted(effective),
        "missed_traps": sorted(want_effective - effective),
        "false_alarms": sorted(effective - want_effective),
        "downgrade_ok": downgraded == want_downgraded,
        "clause_findings": len(clause),
        "grounded_findings": len(grounded),
        "mismatches": result.mismatches,
    }


def summarize(cases: list[dict]) -> dict:
    expected = sum(len(c["expected_traps"]) for c in cases)
    found = sum(len(c["found_traps"]) for c in cases)
    missed = sum(len(c["missed_traps"]) for c in cases)
    false = sum(len(c["false_alarms"]) for c in cases)
    clause = sum(c["clause_findings"] for c in cases)
    return {
        "cases": len(cases),
        "verdict_accuracy": ratio(sum(c["verdict_ok"] for c in cases), len(cases)),
        "trap_recall": ratio(expected - missed, expected),
        "false_alarm_rate": ratio(false, found),
        "downgrade_match": ratio(sum(c["downgrade_ok"] for c in cases), len(cases)),
        "grounding_rate": ratio(sum(c["grounded_findings"] for c in cases), clause),
        "exact_match": ratio(sum(not c["mismatches"] for c in cases), len(cases)),
        "counts": {
            "expected_traps": expected,
            "found_traps": found,
            "missed_traps": missed,
            "false_alarms": false,
            "clause_findings": clause,
        },
    }


def main():
    # Terminal Windows mặc định không phải UTF-8: in tiếng Việt không bị lỗi mã hoá.
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset", type=Path, default=ROOT / "backend/tests/fixtures/cases")
    parser.add_argument("--output", type=Path, default=ROOT / "evaluation/results/analysis.json")
    args = parser.parse_args()

    case_ids = sorted(
        p.name for p in args.dataset.iterdir() if (p / "expected_analysis.json").is_file()
    )
    with tempfile.TemporaryDirectory() as tmp, ThreadPoolExecutor(max_workers=2) as executor:
        pipeline = Pipeline(
            kb=load_knowledge(ROOT / "knowledge"),
            store=SessionStore(Path(tmp), 30),
            executor=executor,
            catalog=FixtureCatalog(args.dataset),
        )
        cases = [evaluate_case(pipeline, case_id) for case_id in case_ids]

    summary = summarize(cases)
    report = {
        "generated_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "dataset": str(args.dataset.relative_to(ROOT)),
        "summary": summary,
        "cases": cases,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")

    print("| Chỉ số | Giá trị |\n|---|---:|")
    for key in (
        "cases",
        "verdict_accuracy",
        "trap_recall",
        "false_alarm_rate",
        "downgrade_match",
        "grounding_rate",
        "exact_match",
    ):
        print(f"| {key} | {summary[key]} |")
    for case in cases:
        if case["mismatches"] or case["missed_traps"] or case["false_alarms"]:
            print(f"\n{case['case']}: thiếu {case['missed_traps']}, báo oan {case['false_alarms']}")
            for line in case["mismatches"]:
                print(f"  - {line}")
    print(f"\nĐã ghi {args.output}")


if __name__ == "__main__":
    main()
