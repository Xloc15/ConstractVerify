"""Explicit real-API acceptance for public blank VN01 and synthetic dev cases only."""

import argparse
import json
import time
from pathlib import Path

import httpx

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--vn01-images", type=Path, required=True)
parser.add_argument("--dev-dataset", type=Path, required=True)
parser.add_argument("--base-url", default="http://127.0.0.1:8000")
parser.add_argument("--output", type=Path, required=True)
args = parser.parse_args()
vn = args.vn01_images
dev = args.dev_dataset
core = [
    "fields." + n
    for n in [
        "principal_stated",
        "amount_received",
        "disbursement_date",
        "interest",
        "repayment",
    ]
]
checks = []
jobs = [
    ("VN01", sorted(vn.glob("*.jpg"))),
    ("clean", list((dev / "case01_clean/images").glob("*.jpg"))),
    ("deduction", list((dev / "case02_deduction/images").glob("*.jpg"))),
]
with httpx.Client(base_url=args.base_url, timeout=240) as c:
    for name, files in jobs:
        row = {"case": name, "pages": len(files)}
        started = time.monotonic()
        try:
            assert files
            sid = c.post("/api/sessions", json={}).json()["session_id"]
            base = "/api/sessions/" + sid
            row["session_id"] = sid
            res = c.post(
                base + "/pages",
                files=[
                    ("files", (p.name, p.read_bytes(), "image/jpeg")) for p in files
                ],
                data={"order": json.dumps(list(range(len(files))))},
            )
            row["upload_http"] = res.status_code
            assert res.status_code == 200
            res = c.post(
                base + "/extraction",
                json={"lender_kind": "unknown" if name == "VN01" else "individual"},
            )
            row["extraction_http"] = res.status_code
            if res.status_code != 200:
                row["error"] = res.json().get("detail", {}).get("code")
            assert res.status_code == 200
            snapshot = res.json()
            e = snapshot["extraction"]
            row["prompt"] = e["meta"]["prompt_version"]
            row["covered_pages"] = sorted(
                {p for cl in e["clauses"] for p in cl["pages"]}
            )
            row["clauses"] = len(e["clauses"])
            row["principal"] = e["fields"]["principal_stated"]["value"]
            row["received"] = e["fields"]["amount_received"]["value"]
            row["unaccounted"] = len(e["unaccounted_amounts"])
            row["scope"] = snapshot["classification"]["scope"]
            print(json.dumps(row), flush=True)
            assert row["prompt"] == "extract.v3"
            assert row["covered_pages"] == list(range(1, len(files) + 1))
            assert row["scope"] != "out_of_scope"
            assert not e["unaccounted_amounts"]
            if name == "VN01":
                assert row["principal"] is None and row["received"] is None
                assert e["fields"]["disbursement_date"]["value"] is None
            else:
                assert row["principal"] == 10000000
            decisions = []
            for m in e["money_items"]:
                assert name == "deduction" and m["amount"] == 2000000
                decisions.append(
                    {
                        "id": m["id"],
                        "payer": "borrower",
                        "payee": "lender",
                        "mandatory": "yes",
                        "refundable": "no",
                        "deducted_from_disbursement": "yes",
                        "timing": "at_disbursement",
                    }
                )
            edits = {
                "extraction_id": e["extraction_id"],
                "lender_kind": "unknown" if name == "VN01" else "individual",
                "confirmed_fields": core
                + [f"money_items[{d['id']}]" for d in decisions],
                "money_item_decisions": decisions,
            }
            review = c.post(base + "/confirm/review", json=edits)
            row["review_http"] = review.status_code
            assert review.status_code == 200
            derived = review.json().get("derived")
            if derived:
                assert name == "deduction" and derived["amount_received"] == 8000000
                edits["confirmed_derived"] = derived["fields"]
            res = c.post(base + "/confirm", json=edits)
            row["confirm_http"] = res.status_code
            if res.status_code != 200:
                row["error"] = res.json().get("detail", {}).get("code")
            assert res.status_code == 200
            confirmed = res.json()["confirmed"]
            res = c.get(base + "/report")
            row["report_http"] = res.status_code
            assert res.status_code == 200
            report = res.json()
            row["branch_status"] = report["branch_status"]
            row["verdict"] = report["verdict"]
            row["findings"] = len(report["findings"])
            row["findings_with_quotes"] = sum(
                f["quote"] is not None for f in report["findings"]
            )
            row["findings_with_citations"] = sum(
                bool(f["citations"]) for f in report["findings"]
            )
            row["legal_rate"] = (report["numbers"] or {}).get("legal_rate")
            row["hash_matches"] = report["input_hash"] == confirmed["hash"]
            assert row["hash_matches"]
            assert report["branch_status"]["clause_analysis"] == "ok"
            if name == "VN01":
                assert row["legal_rate"] is None
            else:
                assert report["numbers"]["amount_received"] == (
                    8000000 if name == "deduction" else 10000000
                )
                assert report["numbers"]["total_paid"] == 10300000
            row["clause_review"] = report["clause_review"]
            row["observations"] = [
                {
                    "kind": note["kind"],
                    "pages": sorted({loc["page"] for loc in note["evidence"]}),
                }
                for note in report["observations"]
            ]
            row["field_states"] = {k: v["data_state"] for k, v in e["fields"].items()}
            clauses = {cl["id"]: cl for cl in e["clauses"]}
            for note in report["observations"]:
                for loc in note["evidence"] + note["applicability"]:
                    assert loc["page"] in clauses[loc["clause_id"]]["pages"]
                    assert (
                        loc["quote"]
                        and loc["quote"] in clauses[loc["clause_id"]]["text"]
                    )
            assert c.get(base + "/report").json() == report
            row["cached_report_matches"] = True
            if name == "VN01":
                assert e["fields"]["interest"]["value"] is None
                for field in ("repayment", "prepayment"):
                    assert e["fields"][field]["evidence"] is not None
                    assert e["fields"][field]["data_state"] == "partial"
                assert report["clause_review"]["status"] == "partial"
            row["passed"] = True
        except Exception as exc:  # noqa: BLE001 - save sanitized failure type for each acceptance case
            row["passed"] = False
            row["exception_type"] = type(exc).__name__
        row["seconds"] = round(time.monotonic() - started, 2)
        checks.append(row)
        args.output.write_text(
            json.dumps(
                {
                    "checks": checks,
                    "all_passed": len(checks) == len(jobs)
                    and all(r["passed"] for r in checks),
                },
                indent=2,
            ),
            encoding="utf-8",
        )
        print(json.dumps(row), flush=True)
if not all(r["passed"] for r in checks):
    raise SystemExit(1)
