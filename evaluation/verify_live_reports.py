"""Exercise confirmation and reports for existing, explicitly synthetic test sessions."""

import json
from pathlib import Path

import httpx

r = Path(__file__).resolve().parents[1]
checks = json.loads(
    (r / "evaluation/results/integration_live_final_2026-11-30.json").read_text(encoding="utf-8")
)["checks"]
results = []
core = [
    f"fields.{n}"
    for n in ["principal_stated", "amount_received", "disbursement_date", "interest", "repayment"]
]
with httpx.Client(base_url="http://127.0.0.1:8000", timeout=150) as c:
    for name in ["clean_1", "deduction", "missing", "phone_photo"]:
        row = next(x for x in checks if x["case"] == name)
        sid = row["session_id"]
        base = f"/api/sessions/{sid}"
        snap = c.get(base + "/extraction").json()
        e = snap["extraction"]
        result = {"case": name, "session_id": sid}
        if snap["classification"]["scope"] != "out_of_scope":
            assert not e["unaccounted_amounts"], "Manual amount review required"
            decisions = []
            for item in e["money_items"]:
                assert name == "deduction" and item["amount"] == 2000000
                # Fixture-specific reviewer input, never part of production auto-confirm.
                decisions.append(
                    {
                        "id": item["id"],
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
                "based_on_version": (snap.get("confirmed") or {}).get("version"),
                "lender_kind": "unknown" if name == "phone_photo" else "individual",
                "confirmed_fields": core + [f"money_items[{d['id']}]" for d in decisions],
                "money_item_decisions": decisions,
                "confirmed_derived": [],
            }
            reviewed = c.post(base + "/confirm/review", json=edits)
            assert reviewed.status_code == 200, reviewed.status_code
            derived = reviewed.json().get("derived")
            if derived:
                assert name == "deduction" and derived["amount_received"] == 8000000
                edits["confirmed_derived"] = derived["fields"]
            confirmed = c.post(base + "/confirm", json=edits)
            result["confirm_http"] = confirmed.status_code
            if confirmed.status_code != 200:
                result["error"] = confirmed.json().get("detail", {}).get("code")
                results.append(result)
                continue
            assert confirmed.json()["confirmed"]["amount_received"]["value"] == (
                8000000 if name == "deduction" else row["received"]
            )
        response = c.get(base + "/report")
        result["report_http"] = response.status_code
        if response.status_code == 200:
            data = response.json()
            latest = c.get(base + "/extraction").json()
            expected = (
                latest["classification"]["input_hash"]
                if latest["classification"]["scope"] == "out_of_scope"
                else latest["confirmed"]["hash"]
            )
            result.update(
                verdict=data["verdict"],
                branch_status=data["branch_status"],
                numbers=data["numbers"],
                findings=len(data["findings"]),
                hash_matches=data["input_hash"] == expected,
            )
            result["passed"] = result["hash_matches"] and bool(data["disclaimer"])
            if name in ["missing", "phone_photo"]:
                result["passed"] &= data["verdict"] == "insufficient"
            else:
                result["passed"] &= (
                    data["numbers"]["amount_received"]
                    == (8000000 if name == "deduction" else 10000000)
                    and data["numbers"]["total_paid"] == 10300000
                )
        else:
            result["passed"] = False
            result["error"] = response.json().get("detail", {}).get("code")
        results.append(result)
target = r / "evaluation/results/integration_reports_2026-11-30.json"
target.write_text(
    json.dumps(
        {
            "checks": results,
            "all_passed": len(results) == 4 and all(x.get("passed") for x in results),
        },
        ensure_ascii=False,
        indent=2,
    ),
    encoding="utf-8",
)
for x in results:
    print(json.dumps(x, ensure_ascii=True))
if not all(x.get("passed") for x in results):
    raise SystemExit(1)
