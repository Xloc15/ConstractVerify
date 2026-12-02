"""Real HTTP acceptance checks. Explicit execution uses the server's configured API quota.
Only synthetic cases and an optional user-authorized photo. No keys or OCR text in report.
"""

import argparse
import json
import tempfile
import time
from pathlib import Path

import httpx
from PIL import Image, ImageDraw, ImageFont


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--photo", type=Path)
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    args = parser.parse_args()

    def photo(case):
        return next(p for p in args.dataset.rglob("page_001.jpg") if case in p.parts)

    checks = []
    with tempfile.TemporaryDirectory(prefix="intake-pages-") as tmp:
        annexes = []
        font = ImageFont.truetype("C:/Windows/Fonts/arial.ttf", 32)
        for n in range(2, 11):
            image = Image.new("RGB", (1200, 1600), "white")
            draw = ImageDraw.Draw(image)
            draw.multiline_text(
                (60, 80),
                (
                    f"PHU LUC HOP DONG - TRANG {n}\n\n"
                    "Hai ben giu ban hop dong de doi chieu.\n"
                    "Phu luc nay khong bo sung khoan thu nao.\n"
                    "Noi dung nay chi dung cho kiem thu phan mem.\n\n"
                    f"Ma trang: PHULUC-{n}"
                ),
                fill="black",
                font=font,
                spacing=24,
            )
            path = Path(tmp) / f"annex{n}.jpg"
            image.save(path, quality=90)
            annexes.append(path)
        jobs = [(f"clean_{i}", [photo("case01_clean")], "clean") for i in range(1, 6)]
        jobs += [
            ("deduction", [photo("case02_deduction")], "deduction"),
            ("missing", [photo("case04_missing")], "missing"),
        ]
        jobs += [
            (f"pages_{n}", [photo("case01_clean"), *annexes[: n - 1]], "clean") for n in (2, 5, 10)
        ]
        if args.photo:
            jobs.append(("phone_photo", [args.photo], "photo"))
        with httpx.Client(base_url=args.base_url, timeout=240) as client:
            for label, files, kind in jobs:
                result = {"case": label, "pages": len(files)}
                start = time.monotonic()
                try:
                    sid = client.post("/api/sessions", json={}).json()["session_id"]
                    result["session_id"] = sid
                    uploaded = client.post(
                        f"/api/sessions/{sid}/pages",
                        files=[("files", (p.name, p.read_bytes(), "image/jpeg")) for p in files],
                        data={"order": json.dumps(list(range(len(files))))},
                    )
                    result["upload_http"] = uploaded.status_code
                    if uploaded.status_code != 200:
                        result["error"] = uploaded.json().get("detail")
                        raise ValueError("upload")
                    res = client.post(
                        f"/api/sessions/{sid}/extraction",
                        json={"lender_kind": "unknown"},
                    )
                    result["extract_http"] = res.status_code
                    if res.status_code != 200:
                        result["error"] = res.json().get("detail")
                        raise ValueError("extraction")
                    data = res.json()
                    e = data["extraction"]
                    f = e["fields"]
                    result.update(
                        model=e["meta"]["model"],
                        prompt=e["meta"]["prompt_version"],
                        principal=f["principal_stated"]["value"],
                        received=f["amount_received"]["value"],
                        money_amounts=[m["amount"] for m in e["money_items"]],
                        unaccounted=len(e["unaccounted_amounts"]),
                    )
                    result["represented_pages"] = sorted(
                        {p for c in e["clauses"] for p in c["pages"]}
                    )
                    review = client.post(
                        f"/api/sessions/{sid}/confirm/review",
                        json={
                            "extraction_id": e["extraction_id"],
                            "lender_kind": "unknown",
                        },
                    )
                    result["review_http"] = review.status_code
                    ok = (
                        review.status_code == 200
                        and result["represented_pages"] == list(range(1, len(files) + 1))
                        and result["prompt"] == "extract.v2"
                    )
                    if kind == "clean":
                        schedule = (f["repayment"]["value"] or {}).get("schedule") or []
                        ok &= (
                            result["principal"] == 10000000
                            and result["received"] == 10000000
                            and f["disbursement_date"]["value"] == "2026-01-01"
                            and any(
                                s["due"] == "2026-04-03" and s["amount"] == 10300000
                                for s in schedule
                            )
                            and not result["money_amounts"]
                        )
                    if kind == "deduction":
                        ok &= (
                            result["principal"] == 10000000
                            and 2000000 in result["money_amounts"]
                            and result["received"] in (None, 8000000)
                        )
                    if kind == "missing":
                        expected = json.loads(
                            next(
                                p
                                for p in args.dataset.rglob("extraction.json")
                                if "case04_missing" in p.parts
                            ).read_text(encoding="utf-8")
                        )
                        ok &= all(
                            f[name]["value"] is None
                            for name in (
                                "amount_received",
                                "disbursement_date",
                                "repayment",
                            )
                            if expected["fields"][name]["value"] is None
                        )
                    if kind == "photo":
                        ok &= result["principal"] is None and result["received"] is None
                    result["passed"] = bool(ok)
                except Exception as exc:
                    result["passed"] = False
                    result["error_type"] = type(exc).__name__
                result["seconds"] = round(time.monotonic() - start, 2)
                checks.append(result)
                args.output.parent.mkdir(parents=True, exist_ok=True)
                args.output.write_text(
                    json.dumps(
                        {
                            "checks": checks,
                            "expected_checks": len(jobs),
                            "all_passed": len(checks) == len(jobs)
                            and all(c["passed"] for c in checks),
                        },
                        ensure_ascii=False,
                        indent=2,
                    ),
                    encoding="utf-8",
                )
                print(json.dumps(result, ensure_ascii=True), flush=True)
                if (result.get("error") or {}).get("code") in {
                    "VISION_RATE_LIMIT",
                    "LLM_RATE_LIMITED",
                }:
                    break
                time.sleep(4)

    if len(checks) != len(jobs) or not all(c["passed"] for c in checks):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
