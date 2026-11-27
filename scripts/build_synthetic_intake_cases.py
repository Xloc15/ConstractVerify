"""Generate artificial development contracts, not real-camera evaluation data.
Run from repo root: backend/.venv/Scripts/python scripts/build_synthetic_intake_cases.py
Expected field values below are authored explicitly; no extraction module is invoked.
"""
import copy
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]


def field(value, text, clause):
    return {"value": value, "status": "found", "raw_text": text, "confidence": 0.95,
            "evidence": {"page": 1, "clause_id": clause, "quote": text, "bbox": None}}


def main():
    empty = {"value": None, "status": "not_stated", "raw_text": None, "confidence": None, "evidence": None}
    clauses = [
        {"id": "c0", "kind": "preamble", "pages": [1], "heading": None, "text": "HỢP ĐỒNG VAY TIỀN (MẪU GIẢ LẬP). Đơn vị VND."},
        {"id": "c1", "kind": "article", "pages": [1], "heading": "Khoản vay", "text": "Gốc 10.000.000đ (mười triệu đồng). Thực nhận 10.000.000đ ngày 2026-01-01."},
        {"id": "c2", "kind": "article", "pages": [1], "heading": "Lịch trả", "text": "Trả 10.300.000đ ngày 2026-04-03, bao gồm 300.000đ tiền lãi."},
    ]
    fields = {name: copy.deepcopy(empty) for name in ["principal_stated", "principal_in_words", "amount_received", "disbursement_date", "term", "interest", "repayment", "late_interest", "breach_penalty", "prepayment", "signature_blocks"]}
    fields.update(principal_stated=field(10_000_000, "Gốc 10.000.000đ", "c1"),
        principal_in_words=field("mười triệu đồng", "mười triệu đồng", "c1"),
        amount_received=field(10_000_000, "Thực nhận 10.000.000đ", "c1"),
        disbursement_date=field("2026-01-01", "2026-01-01", "c1"),
        interest=field({"kind": "lump_sum", "total_amount": 300_000, "method": "unknown", "base": "unknown"}, "300.000đ tiền lãi", "c2"),
        repayment=field({"schedule": [{"due": "2026-04-03", "amount": 10_300_000, "principal_part": 10_000_000, "interest_part": 300_000}], "rule": None}, "Trả 10.300.000đ ngày 2026-04-03", "c2"))
    raw = {"document": {"kind": field("loan_contract", "HỢP ĐỒNG VAY TIỀN", "c0"), "title_text": "HỢP ĐỒNG VAY TIỀN", "currency": field("VND", "VND", "c0")},
           "parties": {"lender": {"name": empty, "kind_hint": empty, "id_number_present": False}, "borrower": {"name": empty, "id_number_present": False}},
           "fields": fields, "money_items": [], "clauses": clauses, "contract_type_signals": []}
    cases = {"case01_clean": copy.deepcopy(raw), "case02_deduction": copy.deepcopy(raw), "case03_daily": copy.deepcopy(raw), "case04_missing": copy.deepcopy(raw), "case05_outside": copy.deepcopy(raw)}
    deduction = cases["case02_deduction"]
    deduction["fields"]["amount_received"] = copy.deepcopy(empty)
    deduction["clauses"][1]["text"] = "Gốc 10.000.000đ (mười triệu đồng). Giải ngân ngày 2026-01-01."
    deduction["clauses"].append({"id": "c3", "kind": "article", "pages": [1], "heading": "Phí", "text": "Phí hồ sơ 2.000.000đ trừ ngay khi giải ngân, không hoàn lại."})
    deduction["money_items"] = [{"id": "m1", "label_in_contract": "phí hồ sơ", "raw_text": "Phí hồ sơ 2.000.000đ", "evidence": {"page": 1, "clause_id": "c3", "quote": "Phí hồ sơ 2.000.000đ", "bbox": None}, "amount_kind": "fixed", "amount": 2_000_000, "payer": "borrower", "payee": "lender", "mandatory": "yes", "payee_designated_by_lender": None, "timing": "at_disbursement", "frequency": None, "occurrences": None, "deducted_from_disbursement": "yes", "refundable": "no", "nature": "service_fee", "nature_reason": "Tên khoản thu trên giấy", "confidence": 0.9}]
    daily = cases["case03_daily"]
    daily["clauses"][2]["text"] = "Trả 110.000đ mỗi ngày trong 100 ngày, bắt đầu 2026-01-02."
    daily["fields"]["interest"] = copy.deepcopy(empty)
    daily["fields"]["repayment"] = field({"schedule": None, "rule": {"frequency": "day", "count": 100, "amount_per_installment": 110_000, "first_due": "2026-01-02", "principal": "installments"}}, daily["clauses"][2]["text"], "c2")
    cases["case04_missing"]["fields"]["disbursement_date"] = copy.deepcopy(empty)
    cases["case04_missing"]["clauses"][1]["text"] = "Gốc 10.000.000đ (mười triệu đồng). Thực nhận 10.000.000đ."
    for name, content in cases.items():
        folder = ROOT / "backend/tests/fixtures/cases" / name
        (folder / "images").mkdir(parents=True, exist_ok=True)
        extraction = dict(content, schema_version="1.0", extraction_id=name,
            meta={"model": "synthetic-authored", "prompt_version": "extract.v1", "created_at": "2026-11-27T00:00:00Z"}, missing=[], inconsistencies=[], unaccounted_amounts=[])
        for filename, data in (("vision.json", content), ("extraction.json", extraction)):
            (folder / filename).write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        # Intentional large font; image is dev-only, not evidence of camera accuracy.
        img = Image.new("RGB", (1400, 1800), "white")
        font_path = Path("C:/Windows/Fonts/arial.ttf")
        font = ImageFont.truetype(str(font_path), 24) if font_path.exists() else ImageFont.load_default(size=24)
        draw = ImageDraw.Draw(img)
        y = 100
        for clause in content["clauses"]:
            import textwrap
            for line in textwrap.wrap(clause["text"], 80):
                draw.text((70, y), line, font=font, fill="black")
                y += 42
            y += 35
        img.save(folder / "images/sample.png")
        (folder / "README.md").write_text("Ảnh hợp đồng giả sinh bằng code, chỉ dùng cho dev. Không phải ảnh chụp thực tế.\n", encoding="utf-8")


if __name__ == "__main__":
    main()
