"""Sinh bộ MOCK DATA cho phần phân tích (Lộc): case06–case12 + đáp án + response LLM #2 giả.

Chạy từ repo root:  <python của backend> scripts/build_mock_analysis_cases.py

- Hợp đồng GIẢ, ảnh sinh bằng code (không có dữ liệu cá nhân thật).
- `extraction.json` đi qua postprocess thật của Hưng 
  (missing, inconsistencies, unaccounted, che PII).
- `classification.json`, `confirmed.json` đi qua classify/confirm thật; quyết định của người dùng
  (`confirm_edits.json`) do script soạn tường minh.
- `expected_analysis.json` là ĐÁP ÁN VIẾT TAY, tính độc lập bằng công thức §8.4 (ghi trong `_calc`),
  KHÔNG sinh từ rule_engine. Test so pipeline với file này.
- `llm/clause_analysis.json`: response LLM #2 giả (ClauseAnalysisOutput) để chạy offline.
Cũng bổ sung `expected_analysis.json` + `llm/clause_analysis.json` cho case01–case05
(không sửa file khác của Hưng).
"""

import copy
import json
import sys
import textwrap
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from app.contracts.errors import AppError  # noqa: E402
from app.contracts.loan import ConfirmEdits  # noqa: E402
from app.modules.classify.service import run as classify  # noqa: E402
from app.modules.confirm.service import run as confirm  # noqa: E402
from app.modules.extraction.postprocess import process  # noqa: E402
from app.modules.extraction.raw_schema import VisionExtraction  # noqa: E402
from app.platform.knowledge.loader import load_knowledge  # noqa: E402

CASES = ROOT / "backend/tests/fixtures/cases"
EMPTY = {
    "value": None,
    "status": "not_stated",
    "raw_text": None,
    "confidence": None,
    "evidence": None,
}
FIELDS = [
    "principal_stated",
    "principal_in_words",
    "amount_received",
    "disbursement_date",
    "term",
    "interest",
    "repayment",
    "late_interest",
    "breach_penalty",
    "prepayment",
    "signature_blocks",
]


def found(value, quote, clause):
    return {
        "value": value,
        "status": "found",
        "raw_text": quote,
        "confidence": 0.95,
        "evidence": {"page": 1, "clause_id": clause, "quote": quote, "bbox": None},
    }


def clause(cid, heading, text, kind="article"):
    return {"id": cid, "kind": kind, "pages": [1], "heading": heading, "text": text}


def money_item(mid, label, quote, cid, amount, **facts):
    item = {
        "id": mid,
        "label_in_contract": label,
        "raw_text": quote,
        "evidence": {"page": 1, "clause_id": cid, "quote": quote, "bbox": None},
        "amount_kind": "fixed",
        "amount": amount,
        "payer": "borrower",
        "payee": "lender",
        "mandatory": "yes",
        "payee_designated_by_lender": None,
        "timing": "at_disbursement",
        "frequency": None,
        "occurrences": None,
        "deducted_from_disbursement": "yes",
        "refundable": "no",
        "nature": "unknown",
        "nature_reason": "Gợi ý của LLM (mock)",
        "confidence": 0.85,
    }
    item.update(facts)
    return item


def decision(item):
    keys = [
        "payer",
        "payee",
        "mandatory",
        "payee_designated_by_lender",
        "refundable",
        "deducted_from_disbursement",
        "amount",
        "occurrences",
        "timing",
        "frequency",
    ]
    return {"id": item["id"], **{k: item[k] for k in keys}}


def raw_contract(clauses, fields, money_items=(), signals=(), lender_hint=None):
    out = {name: copy.deepcopy(EMPTY) for name in FIELDS}
    out.update(fields)
    hint = found(lender_hint, clauses[0]["text"][:20], "c0") if lender_hint else EMPTY
    return {
        "document": {
            "kind": found("loan_contract", "HỢP ĐỒNG VAY TIỀN", "c0"),
            "title_text": "HỢP ĐỒNG VAY TIỀN",
            "currency": found("VND", "VND", "c0"),
        },
        "parties": {
            "lender": {"name": EMPTY, "kind_hint": hint, "id_number_present": False},
            "borrower": {"name": EMPTY, "id_number_present": False},
        },
        "fields": out,
        "money_items": list(money_items),
        "clauses": clauses,
        "contract_type_signals": list(signals),
    }


def raw_finding(cid, trap, quote, kind="unfavorable", chunks=(), confidence=0.8, reason="mock"):
    return {
        "clause_id": cid,
        "trap_code": trap,
        "type": kind,
        "quote": quote,
        "legal_chunk_ids": list(chunks),
        "short_reason": reason,
        "confidence": confidence,
    }


PREAMBLE = "HỢP ĐỒNG VAY TIỀN (MẪU GIẢ LẬP, KHÔNG CÓ THẬT). Đơn vị VND."

# ── Định nghĩa 7 case mới ──
# Mỗi case: raw (vision), lender (người dùng chọn), edits (quyết định người dùng),
# clause (response LLM #2 giả), expected (đáp án viết tay).

MOCKS = {}

# case06: lãi vừa vượt trần (vùng xám 20–22%).
c = [
    clause("c0", None, PREAMBLE, "preamble"),
    clause("c1", "Khoản vay", "Gốc 10.000.000đ. Thực nhận 10.000.000đ ngày 2026-01-01."),
    clause("c2", "Lịch trả", "Trả một lần 12.100.000đ ngày 2027-01-01, gồm 2.100.000đ tiền lãi."),
]
MOCKS["case06_near_cap_above"] = dict(
    readme="Lãi 21%/năm: nằm trong vùng xám ngay trên trần 20% → ⚠️, không bao giờ ✅.",
    raw=raw_contract(
        c,
        {
            "principal_stated": found(10_000_000, "Gốc 10.000.000đ", "c1"),
            "amount_received": found(10_000_000, "Thực nhận 10.000.000đ", "c1"),
            "disbursement_date": found("2026-01-01", "2026-01-01", "c1"),
            "interest": found(
                {
                    "kind": "lump_sum",
                    "total_amount": 2_100_000,
                    "method": "unknown",
                    "base": "unknown",
                },
                "2.100.000đ tiền lãi",
                "c2",
            ),
            "repayment": found(
                {
                    "schedule": [
                        {
                            "due": "2027-01-01",
                            "amount": 12_100_000,
                            "principal_part": 10_000_000,
                            "interest_part": 2_100_000,
                        }
                    ],
                    "rule": None,
                },
                "Trả một lần 12.100.000đ ngày 2027-01-01",
                "c2",
            ),
        },
    ),
    lender="individual",
    decisions=[],
    clause=[],
    expected={
        "_calc": "2.100.000 × 365 / (10.000.000 × 365) = 21,00%",
        "verdict": "caution",
        "verdict_reason_code": "RATE_NEAR_CAP_ABOVE",
        "rate_zone": "near_cap_above",
        "legal_rate_pct": "21.00",
        "total_cost": 2_100_000,
        "total_paid": 12_100_000,
        "zone_depends_on": [],
        "finding_rule_ids": ["R-RATE-CAP"],
        "finding_trap_codes": [],
        "finding_types": ["unfavorable"],
    },
)

# case07: tiền giữ chỗ không rõ hoàn lại → kịch bản nhạy cảm đổi phía ngưỡng 20%.
c = [
    clause("c0", None, PREAMBLE, "preamble"),
    clause("c1", "Khoản vay", "Gốc 10.000.000đ. Thực nhận 10.000.000đ ngày 2026-01-01."),
    clause("c2", "Lịch trả", "Trả 10.300.000đ ngày 2026-04-02, gồm 300.000đ tiền lãi."),
    clause(
        "c3",
        "Tiền giữ chỗ",
        "Bên B nộp tiền giữ chỗ 300.000đ mỗi tháng trong 3 tháng. "
        "Việc hoàn trả do Bên A quyết định.",
    ),
]
deposit = money_item(
    "m1",
    "tiền giữ chỗ",
    "tiền giữ chỗ 300.000đ mỗi tháng",
    "c3",
    300_000,
    timing="periodic",
    frequency="month",
    occurrences=3,
    deducted_from_disbursement="no",
    refundable="unclear",
    nature="collateral_deposit",
)
MOCKS["case07_refundable_unclear"] = dict(
    readme="Tiền giữ chỗ 3 × 300.000đ không rõ hoàn lại: bảo thủ 48,13% (vượt trần), bỏ khoản "
    "này còn 12,03% → kết luận phụ thuộc giả định, tối đa ⚠️ + hỏi bên cho vay.",
    raw=raw_contract(
        c,
        {
            "principal_stated": found(10_000_000, "Gốc 10.000.000đ", "c1"),
            "amount_received": found(10_000_000, "Thực nhận 10.000.000đ", "c1"),
            "disbursement_date": found("2026-01-01", "2026-01-01", "c1"),
            "interest": found(
                {
                    "kind": "lump_sum",
                    "total_amount": 300_000,
                    "method": "unknown",
                    "base": "unknown",
                },
                "300.000đ tiền lãi",
                "c2",
            ),
            "repayment": found(
                {
                    "schedule": [
                        {
                            "due": "2026-04-02",
                            "amount": 10_300_000,
                            "principal_part": 10_000_000,
                            "interest_part": 300_000,
                        }
                    ],
                    "rule": None,
                },
                "Trả 10.300.000đ ngày 2026-04-02",
                "c2",
            ),
        },
        [deposit],
    ),
    lender="individual",
    decisions=[decision(deposit)],
    clause=[
        raw_finding("c3", "T10", "Việc hoàn trả do Bên A quyết định.", chunks=["nq01-2021-hdtp"])
    ],
    expected={
        "_calc": "Chi phí 300.000 + 3 × 300.000 = 1.200.000; dư nợ 10.000.000 suốt 91 ngày "
        "(các khoản trả trước đều vào chi phí) → 1.200.000 × 365 / 910.000.000 = "
        "48,13%. Bỏ tiền giữ chỗ: 300.000 × 365 / 910.000.000 = 12,03%.",
        "verdict": "caution",
        "verdict_reason_code": "RATE_DEPENDS_ON_ASSUMPTION",
        "rate_zone": "above_cap",
        "legal_rate_pct": "48.13",
        "total_cost": 1_200_000,
        "total_paid": 11_200_000,
        "zone_depends_on": ["REFUNDABLE_UNCLEAR_COUNTED"],
        "finding_rule_ids": ["R-RATE-CAP"],
        "finding_trap_codes": ["T10"],
        "finding_types": ["unfavorable"],
    },
)

# case08: phí bảo hiểm bên thứ ba bắt buộc, bị khấu trừ; lãi trong trần → bẫy rate_related bị hạ.
c = [
    clause("c0", None, PREAMBLE, "preamble"),
    clause("c1", "Khoản vay", "Gốc 20.000.000đ. Thực nhận 19.000.000đ ngày 2026-01-01."),
    clause("c2", "Lịch trả", "Trả 20.400.000đ ngày 2026-07-01, gồm 400.000đ tiền lãi."),
    clause(
        "c3",
        "Bảo hiểm",
        "Bên B bắt buộc mua bảo hiểm khoản vay 1.000.000đ tại đơn vị do "
        "Bên A chỉ định, trừ trực tiếp vào tiền giải ngân.",
    ),
]
insurance = money_item(
    "m1",
    "bảo hiểm khoản vay",
    "bảo hiểm khoản vay 1.000.000đ",
    "c3",
    1_000_000,
    payee="third_party",
    payee_designated_by_lender="yes",
    nature="third_party_fee",
)
MOCKS["case08_third_party_fee"] = dict(
    readme="Bảo hiểm bắt buộc 1.000.000đ trả bên thứ ba do bên cho vay chỉ định, bị khấu trừ. "
    "Lãi thực 14,86% (trong trần) → bẫy T14 (rate_related) bị hạ conflict_with_calc; "
    "vẫn ⚠️ vì thực nhận < gốc ghi giấy.",
    raw=raw_contract(
        c,
        {
            "principal_stated": found(20_000_000, "Gốc 20.000.000đ", "c1"),
            "amount_received": found(19_000_000, "Thực nhận 19.000.000đ", "c1"),
            "disbursement_date": found("2026-01-01", "2026-01-01", "c1"),
            "interest": found(
                {
                    "kind": "lump_sum",
                    "total_amount": 400_000,
                    "method": "unknown",
                    "base": "unknown",
                },
                "400.000đ tiền lãi",
                "c2",
            ),
            "repayment": found(
                {
                    "schedule": [
                        {
                            "due": "2026-07-01",
                            "amount": 20_400_000,
                            "principal_part": 20_000_000,
                            "interest_part": 400_000,
                        }
                    ],
                    "rule": None,
                },
                "Trả 20.400.000đ ngày 2026-07-01",
                "c2",
            ),
        },
        [insurance],
    ),
    lender="individual",
    decisions=[decision(insurance)],
    clause=[
        raw_finding(
            "c3",
            "T14",
            "bắt buộc mua bảo hiểm khoản vay 1.000.000đ tại đơn vị do Bên A chỉ định",
            chunks=["nq01-2021-hdtp"],
        )
    ],
    expected={
        "_calc": "Chi phí 20.400.000 − 19.000.000 = 1.400.000; 1.400.000 × 365 / "
        "(19.000.000 × 181) = 14,86%",
        "verdict": "caution",
        "verdict_reason_code": "UNFAVORABLE_TERMS",
        "rate_zone": "within_cap",
        "legal_rate_pct": "14.86",
        "total_cost": 1_400_000,
        "total_paid": 20_400_000,
        "zone_depends_on": [],
        "finding_rule_ids": ["R-PRINCIPAL-GAP"],
        "finding_trap_codes": ["T02", "T14"],
        "finding_types": ["insufficient_basis", "unfavorable"],
        "downgraded_trap_codes": ["T14"],
    },
)

# case09: lãi trong trần nhưng nhiều điều khoản bất lợi (chậm trả, phạt theo ngày, cấm trả trước,
# đơn phương đổi lãi, đòi nợ qua người thân).
c = [
    clause("c0", None, PREAMBLE, "preamble"),
    clause("c1", "Khoản vay", "Gốc 10.000.000đ. Thực nhận 10.000.000đ ngày 2026-01-01."),
    clause(
        "c2",
        "Lãi",
        "Lãi 1%/tháng tính trên gốc. Trả lãi 100.000đ ngày 2026-02-01 và "
        "2026-03-01; trả 10.100.000đ ngày 2026-04-01.",
    ),
    clause(
        "c3",
        "Chậm trả",
        "Chậm trả chịu lãi 0,5%/ngày trên số tiền chậm trả và phạt 200.000đ mỗi ngày.",
    ),
    clause("c4", "Trả trước hạn", "Bên B không được trả nợ trước hạn."),
    clause(
        "c5",
        "Quyền của Bên A",
        "Bên A có quyền điều chỉnh lãi suất mà không cần báo trước. "
        "Khi Bên B chậm trả, Bên A được liên hệ người thân và đồng nghiệp của Bên B.",
    ),
]
MOCKS["case09_unfavorable_terms"] = dict(
    readme="Lãi 12,17%/năm (trong trần) nhưng có lãi chậm trả 0,5%/ngày, phạt theo ngày, cấm trả "
    "trước hạn, đơn phương đổi lãi, đòi nợ qua người thân → ⚠️.",
    raw=raw_contract(
        c,
        {
            "principal_stated": found(10_000_000, "Gốc 10.000.000đ", "c1"),
            "amount_received": found(10_000_000, "Thực nhận 10.000.000đ", "c1"),
            "disbursement_date": found("2026-01-01", "2026-01-01", "c1"),
            "interest": found(
                {
                    "kind": "rate",
                    "rate": "0.01",
                    "period": "month",
                    "method": "on_initial",
                    "base": "principal_stated",
                },
                "Lãi 1%/tháng tính trên gốc",
                "c2",
            ),
            "repayment": found(
                {
                    "schedule": [
                        {
                            "due": "2026-02-01",
                            "amount": 100_000,
                            "principal_part": 0,
                            "interest_part": 100_000,
                        },
                        {
                            "due": "2026-03-01",
                            "amount": 100_000,
                            "principal_part": 0,
                            "interest_part": 100_000,
                        },
                        {
                            "due": "2026-04-01",
                            "amount": 10_100_000,
                            "principal_part": 10_000_000,
                            "interest_part": 100_000,
                        },
                    ],
                    "rule": None,
                },
                c[2]["text"],
                "c2",
            ),
            "late_interest": found(
                {"kind": "rate", "rate": "0.005", "period": "day", "base": "overdue_amount"},
                "lãi 0,5%/ngày trên số tiền chậm trả",
                "c3",
            ),
            "breach_penalty": found(
                {
                    "kind": "fixed_amount",
                    "amount": 200_000,
                    "period": "day",
                    "base": "overdue_amount",
                },
                "phạt 200.000đ mỗi ngày",
                "c3",
            ),
            "prepayment": found(
                {"allowed": "no", "fee_kind": "none"}, "Bên B không được trả nợ trước hạn.", "c4"
            ),
        },
    ),
    lender="individual",
    decisions=[],
    clause=[
        raw_finding(
            "c5",
            "T09",
            "Bên A có quyền điều chỉnh lãi suất mà không cần báo trước.",
            chunks=["bvqlntd2023-d25"],
        ),
        raw_finding(
            "c5",
            "T11",
            "Bên A được liên hệ người thân và đồng nghiệp của Bên B.",
            kind="fraud_signal",
        ),
    ],
    expected={
        "_calc": "Chi phí 300.000; trả trước vào chi phí → dư nợ 10.000.000 trong 90 ngày "
        "→ 300.000 × 365 / 900.000.000 = 12,17%. T11 LLM trả fraud_signal bị kẹp "
        "về max_type unfavorable.",
        "verdict": "caution",
        "verdict_reason_code": "UNFAVORABLE_TERMS",
        "rate_zone": "within_cap",
        "legal_rate_pct": "12.17",
        "total_cost": 300_000,
        "total_paid": 10_300_000,
        "zone_depends_on": [],
        "finding_rule_ids": ["R-BREACH-PENALTY", "R-LATE-INTEREST", "R-PREPAYMENT"],
        "finding_trap_codes": ["T06", "T07", "T08", "T09", "T11"],
        "finding_types": ["unfavorable"],
    },
)

# case10: app vay góp ngày + phí dịch vụ trừ trước → lãi thực > 110% → ❌.
c = [
    clause("c0", None, "HỢP ĐỒNG VAY TIỀN QUA ỨNG DỤNG (MẪU GIẢ LẬP). Đơn vị VND.", "preamble"),
    clause("c1", "Khoản vay", "Gốc 5.000.000đ. Giải ngân ngày 2026-01-01."),
    clause("c2", "Phí", "Phí dịch vụ 1.000.000đ trừ ngay khi giải ngân, không hoàn lại."),
    clause("c3", "Góp ngày", "Góp 60.000đ mỗi ngày trong 100 ngày, bắt đầu 2026-01-02."),
    clause("c4", "Giấy tờ", "Bên B giao bản gốc căn cước cho Bên A giữ đến khi trả hết nợ."),
]
fee = money_item(
    "m1", "phí dịch vụ", "Phí dịch vụ 1.000.000đ", "c2", 1_000_000, nature="disguised_interest"
)
MOCKS["case10_app_daily_fraud"] = dict(
    readme="App vay: thực nhận 4.000.000đ (trừ phí 1.000.000đ), góp 60.000đ × 100 ngày → lãi thực "
    "≈ 271,72%/năm → 🚨 ❌. Một finding LLM có quote bịa bị hạ quote_not_substring.",
    raw=raw_contract(
        c,
        {
            "principal_stated": found(5_000_000, "Gốc 5.000.000đ", "c1"),
            "disbursement_date": found("2026-01-01", "2026-01-01", "c1"),
            "repayment": found(
                {
                    "schedule": None,
                    "rule": {
                        "frequency": "day",
                        "count": 100,
                        "amount_per_installment": 60_000,
                        "first_due": "2026-01-02",
                        "principal": "installments",
                    },
                },
                c[3]["text"],
                "c3",
            ),
        },
        [fee],
        signals=[
            {
                "code": "app_platform",
                "evidence": {"page": 1, "clause_id": "c0", "quote": "ỨNG DỤNG", "bbox": None},
            }
        ],
    ),
    lender="app_lender",
    decisions=[decision(fee)],
    # coverage.py chưa tính amount_per_installment → "60.000đ" thành u1; người dùng xác nhận
    # đây là một phần của lịch trả (đúng thao tác trên ConfirmScreen).
    unaccounted=[{"id": "u1", "action": "part_of_field", "field": "fields.repayment"}],
    clause=[
        raw_finding(
            "c3",
            "T05",
            "Góp 60.000đ mỗi ngày trong 100 ngày",
            chunks=["blds2015-d468-k1", "khong-ton-tai-d999"],
        ),
        raw_finding("c4", "T12", "Bên B giao bản gốc căn cước cho Bên A giữ"),
        raw_finding("c2", "T01", "Phí tư vấn 1.000.000đ bắt buộc", reason="quote bịa"),
    ],
    expected={
        "_calc": "Thực nhận 4.000.000, trả 6.000.000 → chi phí 2.000.000. 33 kỳ đầu + "
        "20.000 kỳ 34 vào chi phí; Σ dư nợ × ngày = 4.000.000 × 34 + Σ_{j=0}^{65}"
        "(3.960.000 − 60.000 j) = 268.660.000.000 → 2.000.000 × 365 / "
        "268.660.000 = 271,72%.",
        "verdict": "high_risk",
        "verdict_reason_code": "RATE_CRIMINAL_LEVEL",
        "rate_zone": "criminal_level",
        "legal_rate_pct": "271.72",
        "total_cost": 2_000_000,
        "total_paid": 6_000_000,
        "zone_depends_on": [],
        "finding_rule_ids": ["R-CRIMINAL-MULT", "R-PRINCIPAL-GAP"],
        "finding_trap_codes": ["T01", "T02", "T05", "T12"],
        "finding_types": ["fraud_signal", "insufficient_basis", "unfavorable"],
        "downgraded_trap_codes": ["T01"],
    },
)

# case11: người dùng chọn "cá nhân" nhưng hợp đồng có tên công ty tài chính → needs_verification.
c = [
    clause(
        "c0",
        None,
        "HỢP ĐỒNG VAY TIỀN (MẪU GIẢ LẬP). Bên A: Công ty Tài chính ABC. Đơn vị VND.",
        "preamble",
    ),
    clause("c1", "Khoản vay", "Gốc 10.000.000đ. Thực nhận 10.000.000đ ngày 2026-01-01."),
    clause("c2", "Lịch trả", "Trả 13.000.000đ ngày 2026-04-03, gồm 3.000.000đ tiền lãi."),
]
MOCKS["case11_needs_verification"] = dict(
    readme="Lãi 119,02% nhưng hợp đồng có tín hiệu công ty tài chính mâu thuẫn lựa chọn 'cá nhân' "
    "→ needs_verification: finding về lãi bị hạ tối đa ⚠️, kết luận ⚠️.",
    raw=raw_contract(
        c,
        {
            "principal_stated": found(10_000_000, "Gốc 10.000.000đ", "c1"),
            "amount_received": found(10_000_000, "Thực nhận 10.000.000đ", "c1"),
            "disbursement_date": found("2026-01-01", "2026-01-01", "c1"),
            "interest": found(
                {
                    "kind": "lump_sum",
                    "total_amount": 3_000_000,
                    "method": "unknown",
                    "base": "unknown",
                },
                "3.000.000đ tiền lãi",
                "c2",
            ),
            "repayment": found(
                {
                    "schedule": [
                        {
                            "due": "2026-04-03",
                            "amount": 13_000_000,
                            "principal_part": 10_000_000,
                            "interest_part": 3_000_000,
                        }
                    ],
                    "rule": None,
                },
                "Trả 13.000.000đ ngày 2026-04-03",
                "c2",
            ),
        },
        signals=[
            {
                "code": "credit_institution_name",
                "evidence": {
                    "page": 1,
                    "clause_id": "c0",
                    "quote": "Công ty Tài chính ABC",
                    "bbox": None,
                },
            }
        ],
    ),
    lender="individual",
    decisions=[],
    clause=[],
    expected={
        "_calc": "3.000.000 × 365 / (10.000.000 × 92) = 119,02%",
        "verdict": "caution",
        "verdict_reason_code": "RATE_VERY_HIGH_NEEDS_VERIFICATION",
        "rate_zone": "criminal_level",
        "legal_rate_pct": "119.02",
        "total_cost": 3_000_000,
        "total_paid": 13_000_000,
        "zone_depends_on": [],
        "finding_rule_ids": ["R-CRIMINAL-MULT"],
        "finding_trap_codes": [],
        "finding_types": ["unfavorable"],
    },
)

# case12: số tiền chưa được giải thích, người dùng chưa xử lý → chặn tính → ❓.
c = [
    clause("c0", None, PREAMBLE, "preamble"),
    clause("c1", "Khoản vay", "Gốc 10.000.000đ. Thực nhận 10.000.000đ ngày 2026-01-01."),
    clause("c2", "Lịch trả", "Trả 10.300.000đ ngày 2026-04-03, gồm 300.000đ tiền lãi."),
    clause("c3", "Chi phí khác", "Bên B chịu chi phí phát sinh 500.000đ khi ký hợp đồng."),
]
MOCKS["case12_unaccounted"] = dict(
    readme="Có số tiền 500.000đ chưa được giải thích và người dùng chưa xử lý → không tính lãi, "
    "kết luận ❓ (RATE_UNKNOWN).",
    raw=raw_contract(
        c,
        {
            "principal_stated": found(10_000_000, "Gốc 10.000.000đ", "c1"),
            "amount_received": found(10_000_000, "Thực nhận 10.000.000đ", "c1"),
            "disbursement_date": found("2026-01-01", "2026-01-01", "c1"),
            "interest": found(
                {
                    "kind": "lump_sum",
                    "total_amount": 300_000,
                    "method": "unknown",
                    "base": "unknown",
                },
                "300.000đ tiền lãi",
                "c2",
            ),
            "repayment": found(
                {
                    "schedule": [
                        {
                            "due": "2026-04-03",
                            "amount": 10_300_000,
                            "principal_part": 10_000_000,
                            "interest_part": 300_000,
                        }
                    ],
                    "rule": None,
                },
                "Trả 10.300.000đ ngày 2026-04-03",
                "c2",
            ),
        },
    ),
    lender="individual",
    decisions=[],
    clause=[raw_finding("c3", "T01", "Bên B chịu chi phí phát sinh 500.000đ khi ký hợp đồng.")],
    expected={
        "_calc": "unaccounted_amounts[u1] chưa có quyết định → blocks_calculation",
        "verdict": "insufficient",
        "verdict_reason_code": "RATE_UNKNOWN",
        "rate_zone": "unknown",
        "legal_rate_pct": None,
        "zone_depends_on": [],
        "finding_rule_ids": ["R-DATA-MISSING"],
        "finding_trap_codes": ["T01"],
    },
)

# ── Bổ sung cho case01–case05 (chỉ thêm 2 file, không sửa file của Hưng) ──
EXISTING = {
    "case01_clean": dict(
        clause=[],
        expected={
            "_calc": "300.000 × 365 / (10.000.000 × 92) = 11,90%",
            "verdict": "safe",
            "verdict_reason_code": "SAFE",
            "rate_zone": "within_cap",
            "legal_rate_pct": "11.90",
            "total_cost": 300_000,
            "total_paid": 10_300_000,
            "finding_rule_ids": [],
            "finding_trap_codes": [],
        },
    ),
    "case02_deduction": dict(
        clause=[
            raw_finding(
                "c3",
                "T02",
                "Phí hồ sơ 2.000.000đ trừ ngay khi giải ngân",
                chunks=["nq01-2021-hdtp"],
            )
        ],
        expected={
            "_calc": "Rule.md §7.4: 2.300.000 × 365 / (8.000.000 × 92) = 114,06%",
            "verdict": "high_risk",
            "verdict_reason_code": "RATE_CRIMINAL_LEVEL",
            "rate_zone": "criminal_level",
            "legal_rate_pct": "114.06",
            "total_cost": 2_300_000,
            "total_paid": 10_300_000,
            "finding_rule_ids": ["R-CRIMINAL-MULT", "R-PRINCIPAL-GAP"],
            "finding_trap_codes": ["T02"],
            "finding_types": ["fraud_signal", "unfavorable"],
        },
    ),
    "case03_daily": dict(
        clause=[
            raw_finding(
                "c2", "T05", "Trả 110.000đ mỗi ngày trong 100 ngày", chunks=["blds2015-d468-k1"]
            )
        ],
        expected={
            "_calc": "Chi phí 1.000.000; dư nợ 10.000.000 × 10 ngày + Σ_{j=0}^{89}"
            "(9.900.000 − 110.000 j) = 550.450.000 → 66,31%",
            "verdict": "caution",
            "verdict_reason_code": "RATE_ABOVE_CAP",
            "rate_zone": "above_cap",
            "legal_rate_pct": "66.31",
            "total_cost": 1_000_000,
            "total_paid": 11_000_000,
            "finding_rule_ids": ["R-RATE-CAP"],
            "finding_trap_codes": ["T05"],
        },
    ),
    "case04_missing": dict(
        clause=[],
        expected={
            "verdict": "insufficient",
            "verdict_reason_code": "RATE_UNKNOWN",
            "rate_zone": "unknown",
            "legal_rate_pct": None,
            "finding_rule_ids": ["R-DATA-MISSING"],
        },
    ),
    "case05_outside": dict(
        clause=[],
        expected={
            "verdict": "insufficient",
            "verdict_reason_code": "OUT_OF_SCOPE_CREDIT_INSTITUTION",
            "finding_rule_ids": [],
            "finding_trap_codes": [],
        },
    ),
}


def write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = data if isinstance(data, str) else json.dumps(data, ensure_ascii=False, indent=2)
    path.write_text(text + ("" if text.endswith("\n") else "\n"), encoding="utf-8")


def render_image(clauses, path: Path) -> None:
    img = Image.new("RGB", (1400, 1800), "white")
    font_path = Path("C:/Windows/Fonts/arial.ttf")
    font = (
        ImageFont.truetype(str(font_path), 24)
        if font_path.exists()
        else ImageFont.load_default(size=24)
    )
    draw, y = ImageDraw.Draw(img), 100
    for item in clauses:
        for line in textwrap.wrap(item["text"], 80):
            draw.text((70, y), line, font=font, fill="black")
            y += 42
        y += 35
    path.parent.mkdir(parents=True, exist_ok=True)
    img.save(path)


def main() -> None:
    kb = load_knowledge(ROOT / "knowledge")
    for name, spec in MOCKS.items():
        folder = CASES / name
        raw = VisionExtraction.model_validate(spec["raw"])
        extraction = process(raw, kb.intake, "mock-authored")
        extraction = extraction.model_copy(update={"extraction_id": name})
        classification = classify(extraction, spec["lender"], kb)
        edits = ConfirmEdits(
            extraction_id=name,
            money_item_decisions=spec["decisions"],
            unaccounted_decisions=spec.get("unaccounted", []),
        )
        try:
            confirmed = confirm(extraction, classification, edits, None)
        except AppError as exc:
            if exc.code != "CONFIRM_DERIVED_REQUIRED":
                raise
            # Quyết định soạn tường minh cho mock: người dùng đã xem và xác nhận giá trị suy ra.
            edits = edits.model_copy(update={"confirmed_derived": exc.detail["fields"]})
            confirmed = confirm(extraction, classification, edits, None)
        render_image(spec["raw"]["clauses"], folder / "images/sample.png")
        write_json(folder / "vision.json", raw.model_dump(mode="json"))
        write_json(folder / "extraction.json", extraction.model_dump_json(indent=2))
        write_json(folder / "classification.json", classification.model_dump_json(indent=2))
        write_json(folder / "confirm_edits.json", edits.model_dump_json(indent=2))
        write_json(folder / "confirmed.json", confirmed.model_dump_json(indent=2))
        write_json(folder / "llm/clause_analysis.json", {"findings": spec["clause"]})
        write_json(folder / "expected_analysis.json", spec["expected"])
        (folder / "README.md").write_text(
            "MOCK (Lộc): hợp đồng giả, ảnh sinh bằng code, chỉ dùng cho dev.\n\n"
            + spec["readme"]
            + "\n",
            encoding="utf-8",
        )
        print(name, classification.scope, "unresolved:", [u.field for u in confirmed.unresolved])
    for name, spec in EXISTING.items():
        folder = CASES / name
        write_json(folder / "llm/clause_analysis.json", {"findings": spec["clause"]})
        write_json(folder / "expected_analysis.json", spec["expected"])


if __name__ == "__main__":
    main()
