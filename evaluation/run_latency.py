"""Đo thời gian từng bước của pipeline qua HTTP nội bộ (A2, Problem_Analysis.md).

Chạy luồng đầy đủ upload → extraction → confirm → report cho từng case, đọc
`GET /api/sessions/{id}/timings`, rồi tổng hợp p50/p95 theo bước.

Mặc định không gọi dịch vụ AI nào (LLM_PROVIDER=fake, EXTRACTION_MODE=fixture): chỉ đo phần code.
Muốn đo với LLM thật (tốn quota/phí):

    backend/.venv/Scripts/python evaluation/run_latency.py \
        --provider real --extraction real --yes-real

case10 và case12 hiện dừng ở bước confirm (CONFIRM_REVIEW_REQUIRED): confirm_edits.json của hai
case này chưa có quyết định cho mọi mục chờ duyệt. Script ghi lại vào `failed_runs`, không tự đoán.

Kết quả: evaluation/results/latency.json và bảng Markdown in ra màn hình.
"""

import argparse
import json
import logging
import math
import statistics
import sys
import tempfile
from collections import defaultdict
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
# ruff: noqa: E402
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app

CORE_FIELDS = ("principal_stated", "amount_received", "disbursement_date", "interest", "repayment")


def percentile(values: list[float], pct: float) -> float:
    """Nearest-rank: không nội suy, nên p95 luôn là một lần đo có thật."""
    ordered = sorted(values)
    rank = max(1, math.ceil(pct / 100 * len(ordered)))
    return ordered[rank - 1]


def edits_for(case_dir: Path) -> dict | None:
    path = case_dir / "confirm_edits.json"
    if not path.exists():
        return None
    body = json.loads(path.read_text(encoding="utf-8"))
    body["confirmed_fields"] = [f"fields.{n}" for n in CORE_FIELDS] + [
        f"money_items[{m['id']}]" for m in body.get("money_item_decisions", [])
    ]
    return body


def confirm(client: TestClient, sid: str, edits: dict) -> str | None:
    """Xác nhận như người dùng: chấp nhận số code suy ra, cảnh báo và mục chờ duyệt nếu API
    yêu cầu. Trả None nếu thành công, ngược lại là mã lỗi cuối cùng."""
    code = None
    for _ in range(5):
        r = client.post(f"/api/sessions/{sid}/confirm", json=edits)
        if r.is_success:
            return None
        detail = r.json().get("detail", {})
        code, extra = detail.get("code"), detail.get("detail") or {}
        pending = set(extra.get("pending", [])) - set(edits["confirmed_fields"])
        if code == "CONFIRM_DERIVED_REQUIRED" and extra.get("fields"):
            edits = {**edits, "confirmed_derived": extra["fields"]}
        elif code == "CONFIRM_ACK_REQUIRED" and extra.get("warning"):
            warnings = [*edits.get("acknowledged_warnings", []), extra["warning"]]
            edits = {**edits, "acknowledged_warnings": warnings}
        elif code == "CONFIRM_REVIEW_REQUIRED" and pending:
            edits = {**edits, "confirmed_fields": [*edits["confirmed_fields"], *sorted(pending)]}
        else:
            return code
    return code


def run_case(client: TestClient, case_dir: Path) -> dict:
    classification = json.loads((case_dir / "classification.json").read_text(encoding="utf-8"))
    lender = classification.get("lender_kind_user", "unknown")
    image = next((case_dir / "images").iterdir())
    sid = client.post("/api/sessions").json()["session_id"]
    outcome = {"case": case_dir.name, "ok": False, "stage": "upload"}
    r = client.post(
        f"/api/sessions/{sid}/pages",
        files=[("files", (image.name, image.read_bytes(), "image/png"))],
        data={"order": "[0]"},
    )
    if r.is_success:
        outcome["stage"] = "extraction"
        r = client.post(f"/api/sessions/{sid}/extraction", json={"lender_kind": lender})
    if r.is_success:
        status = r.json()["status"]
        outcome["llm_calls"] = llm_calls(r.json().get("extraction") or {})
        edits = edits_for(case_dir)
        if status != "out_of_scope" and edits is not None:
            outcome["stage"] = "confirm"
            error = confirm(client, sid, edits)
            if error is not None:
                outcome["error_code"], r = error, None
        if r is not None:
            outcome["stage"] = "report"
            r = client.get(f"/api/sessions/{sid}/report")
            outcome["ok"] = r.is_success
            if r.is_success:
                outcome["stage"] = "done"
                outcome["verdict"] = r.json()["verdict"]
    if r is not None and not r.is_success:
        outcome["error_code"] = (r.json().get("detail") or {}).get("code")
    outcome["steps"] = client.get(f"/api/sessions/{sid}/timings").json()["steps"]
    client.delete(f"/api/sessions/{sid}")
    return outcome


def llm_calls(extraction: dict) -> list[dict]:
    """Số đo từng lượt gọi LLM của bước extraction (không có nội dung hợp đồng)."""
    rows = list((extraction.get("meta") or {}).get("llm_metrics") or [])
    for page in extraction.get("page_readings") or []:
        if not page.get("cache_hit"):
            rows += page.get("reader_metrics") or []
    return rows


def llm_summary(runs: list[dict]) -> dict:
    """Token trung bình mỗi hợp đồng và phân bố lỗi theo phase (request/response/validate)."""
    per_run, phases = [], defaultdict(int)
    for run in runs:
        calls = run.get("llm_calls") or []
        if not calls:
            continue
        per_run.append(
            {
                key: sum(c.get(key) or 0 for c in calls)
                for key in ("prompt_tokens", "completion_tokens", "reasoning_tokens")
            }
            | {"calls": len(calls)}
        )
        for call in calls:
            phases[call.get("phase") or "unknown"] += 1
    if not per_run:
        return {"runs_with_llm": 0}
    return {
        "runs_with_llm": len(per_run),
        **{
            f"mean_{key}": round(statistics.fmean(r[key] for r in per_run), 1)
            for key in ("calls", "prompt_tokens", "completion_tokens", "reasoning_tokens")
        },
        "phases": dict(phases),
    }


def summarize(runs: list[dict]) -> dict:
    durations, errors = defaultdict(list), defaultdict(int)
    for run in runs:
        for step in run["steps"]:
            durations[step["step"]].append(step["duration_ms"])
            errors[step["step"]] += not step["ok"]
    return {
        step: {
            "n": len(values),
            "errors": errors[step],
            "p50_ms": percentile(values, 50),
            "p95_ms": percentile(values, 95),
            "max_ms": max(values),
            "mean_ms": round(statistics.fmean(values), 1),
        }
        for step, values in durations.items()
    }


def markdown(summary: dict) -> str:
    lines = [
        "| Bước | n | Lỗi | p50 (ms) | p95 (ms) | max (ms) |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for step, s in sorted(summary.items(), key=lambda kv: -kv[1]["p50_ms"]):
        lines.append(
            f"| {step} | {s['n']} | {s['errors']} | {s['p50_ms']:.1f} "
            f"| {s['p95_ms']:.1f} | {s['max_ms']:.1f} |"
        )
    return "\n".join(lines)


def main():
    # Terminal Windows mặc định không phải UTF-8: in tiếng Việt không bị lỗi mã hoá.
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser()
    parser.add_argument("--provider", choices=["fake", "real", "replay"], default="fake")
    parser.add_argument("--extraction", choices=["fixture", "real"], default="fixture")
    parser.add_argument("--runs", type=int, default=3, help="Số lần chạy mỗi case")
    parser.add_argument("--case", action="append", help="Chỉ chạy case này (lặp được)")
    parser.add_argument("--dataset", type=Path, default=ROOT / "backend/tests/fixtures/cases")
    parser.add_argument("--env-file", type=Path, default=ROOT / ".env")
    parser.add_argument("--output", type=Path, default=ROOT / "evaluation/results/latency.json")
    parser.add_argument("--verbose", action="store_true", help="In log JSON của từng bước")
    parser.add_argument(
        "--yes-real", action="store_true", help="Xác nhận chấp nhận gọi API thật (tốn phí)"
    )
    args = parser.parse_args()
    if (args.provider == "real" or args.extraction == "real") and not args.yes_real:
        parser.error("Chế độ real gọi dịch vụ AI thật và tốn phí; thêm --yes-real để xác nhận.")
    load_dotenv(args.env_file, override=False)

    cases = sorted(p for p in args.dataset.iterdir() if (p / "images").is_dir())
    if args.case:
        cases = [p for p in cases if p.name in set(args.case)]
    with tempfile.TemporaryDirectory() as tmp:
        config = replace(
            Settings(),
            app_env="prod",
            llm_provider=args.provider,
            extraction_mode=args.extraction,
            demo_mode=False,
            session_dir=Path(tmp),
        )
        runs = []
        with TestClient(create_app(config)) as client:
            if not args.verbose:
                # create_app cấu hình log JSON cho "app"; chỉ giữ cảnh báo/lỗi khi đo.
                logging.getLogger("app").setLevel(logging.WARNING)
            for i in range(args.runs):
                for case_dir in cases:
                    result = run_case(client, case_dir)
                    result["run"] = i + 1
                    runs.append(result)
                    mark = "ok " if result["ok"] else "ERR"
                    print(f"[{mark}] lần {i + 1} {case_dir.name} ({result['stage']})", flush=True)

    summary = summarize(runs)
    report = {
        "generated_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "provider": args.provider,
        "extraction": args.extraction,
        "runs_per_case": args.runs,
        "cases": [p.name for p in cases],
        "failed_runs": [
            {k: r.get(k) for k in ("case", "run", "stage", "error_code")}
            for r in runs
            if not r["ok"]
        ],
        "summary": summary,
        "llm": llm_summary(runs),
        "runs": runs,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    print()
    print(markdown(summary))
    print()
    print("LLM (bước extraction):", json.dumps(report["llm"], ensure_ascii=False))
    print(f"\nĐã ghi {args.output}")


if __name__ == "__main__":
    main()
