"""Hợp đồng thuê nhà ở (ADR 0005): trích có bằng chứng, xác nhận, quy tắc, rà soát, báo cáo."""

from datetime import date

import pytest

from app.contracts.enums import BranchStatus, FindingType, Verdict
from app.contracts.errors import AppError
from app.contracts.extraction import Clause
from app.contracts.rental import RentalEdits
from app.modules.rental import grounding
from app.modules.rental import service as rental
from app.platform.llm.fake import FakeLLM

CLAUSES = [
    Clause(
        id="c1",
        kind="preamble",
        pages=[1],
        text="HỢP ĐỒNG THUÊ NHÀ Ở\nBên cho thuê: Bên A\nBên thuê: Bên B",
    ),
    Clause(
        id="c2",
        kind="article",
        pages=[1],
        text=(
            "Điều 1. Giá thuê và đặt cọc\n"
            "Giá thuê là 4.000.000 đồng/tháng, trả 3 tháng một lần.\n"
            "Bên thuê đặt cọc 16.000.000 đồng."
        ),
    ),
    Clause(
        id="c3",
        kind="article",
        pages=[2],
        text=(
            "Điều 2. Thời hạn\nThời hạn thuê 1 năm kể từ ngày 01/01/2027.\n"
            "Bên thuê muốn trả nhà phải báo trước 60 ngày.\n"
            "Bên cho thuê báo trước 15 ngày khi cần lấy lại nhà.\n"
            "Bên cho thuê được tăng giá thuê bất cứ lúc nào theo giá thị trường."
        ),
    ),
]


def facts(**override):
    fields = [
        {"path": "monthly_rent", "value": "4000000", "clause": 2, "line_start": 2,
         "line_end": 2, "status": "found"},
        {"path": "payment_cycle_months", "value": "3", "clause": 2, "line_start": 2,
         "line_end": 2, "status": "found"},
        {"path": "deposit", "value": "16000000", "clause": 2, "line_start": 3,
         "line_end": 3, "status": "found"},
        {"path": "term_months", "value": "12", "clause": 3, "line_start": 2,
         "line_end": 2, "status": "found"},
        {"path": "start_date", "value": "2027-01-01", "clause": 3, "line_start": 2,
         "line_end": 2, "status": "found"},
        {"path": "tenant_notice_days", "value": "60", "clause": 3, "line_start": 3,
         "line_end": 3, "status": "found"},
        {"path": "landlord_notice_days", "value": "15", "clause": 3, "line_start": 4,
         "line_end": 4, "status": "found"},
        {"path": "rent_increase_terms", "value": "", "clause": 3, "line_start": 5,
         "line_end": 5, "status": "found"},
    ]  # fmt: skip
    for item in fields:
        item.update(override.get(item["path"], {}))
    return {"fields": fields}


@pytest.fixture
def extraction(kb):
    return rental.extract(CLAUSES, FakeLLM({"RentalRawFacts": facts()}), kb)


def test_money_and_dates_are_read_from_vietnamese_text():
    assert grounding.money_values("Giá thuê 4.000.000 đồng, cọc 3,5 triệu, phí 500k") >= {
        4_000_000,
        3_500_000,
        500_000,
    }
    assert grounding.date_values("kể từ ngày 01/01/2027") == {date(2027, 1, 1)}
    assert grounding.supported("count", 12, "Thời hạn thuê 1 năm", "term_months")
    assert not grounding.supported("money", 5_000_000, "Giá thuê là 4.000.000 đồng")


def test_extract_grounds_values_in_source_lines(extraction):
    f = extraction.fields
    assert f["monthly_rent"].value == 4_000_000 and f["monthly_rent"].status == "found"
    assert (
        f["monthly_rent"].evidence.quote == "Giá thuê là 4.000.000 đồng/tháng, trả 3 tháng một lần."
    )
    assert f["term_months"].value == 12 and f["term_months"].status == "found"
    # Trường chữ: giá trị là nguyên văn dòng nguồn, không phải chữ AI tự viết.
    assert f["rent_increase_terms"].value.startswith("Bên cho thuê được tăng giá")
    assert f["deposit_refund_days"].status == "not_stated"
    assert extraction.type_check.detected == "rental_housing"
    assert extraction.type_check.matches_choice


def test_value_not_in_quote_becomes_ambiguous_not_dropped(kb):
    out = rental.extract(
        CLAUSES, FakeLLM({"RentalRawFacts": facts(monthly_rent={"value": "5000000"})}), kb
    )
    item = out.fields["monthly_rent"]
    assert item.value == 5_000_000 and item.status == "ambiguous" and item.note


def test_bad_line_reference_and_unknown_path_are_rejected(kb):
    raw = facts(deposit={"line_start": 40, "line_end": 41})
    raw["fields"].append(
        {
            "path": "tenant_name",
            "value": "x",
            "clause": 1,
            "line_start": 1,
            "line_end": 1,
            "status": "found",
        }  # fmt: skip
    )
    out = rental.extract(CLAUSES, FakeLLM({"RentalRawFacts": raw}), kb)
    assert out.fields["deposit"].status == "not_stated"
    assert "tenant_name" not in out.fields


def test_type_check_flags_a_loan_contract(kb):
    loan = [Clause(id="c1", kind="preamble", pages=[1],
                   text="HỢP ĐỒNG VAY TIỀN\nBên cho vay, bên vay, lãi suất 2%/tháng")]  # fmt: skip
    check = rental.detect_type(loan, "rental_housing", kb)
    assert check.detected == "loan" and not check.matches_choice


def test_confirm_requires_review_and_rent(extraction, kb):
    with pytest.raises(AppError, match="CONFIRM_REVIEW_REQUIRED"):
        rental.confirm(extraction, RentalEdits(values={}, reviewed=False), kb, version=1)
    with pytest.raises(AppError, match="CONFIRM_MISSING"):
        rental.confirm(
            extraction, RentalEdits(values={"monthly_rent": None}, reviewed=True), kb, version=1
        )
    with pytest.raises(AppError, match="CONFIRM_INVALID"):
        rental.confirm(
            extraction, RentalEdits(values={"deposit": -1}, reviewed=True), kb, version=1
        )
    ok = rental.confirm(
        extraction, RentalEdits(values={"deposit": 8_000_000}, reviewed=True), kb, version=1
    )
    assert ok.values["deposit"] == 8_000_000 and ok.sources["deposit"] == "edited"
    assert ok.sources["monthly_rent"] == "extracted"


def test_rules_and_traps_build_capped_report(extraction, kb):
    confirmed = rental.confirm(extraction, RentalEdits(values={}, reviewed=True), kb, version=1)
    llm = FakeLLM(
        {
            "RentalRawReview": {
                "hits": [
                    {"trap_code": "TR02", "clause": 3, "line_start": 5, "line_end": 5},
                    {"trap_code": "TR99", "clause": 3, "line_start": 5, "line_end": 5},
                    {"trap_code": "TR01", "clause": 9, "line_start": 1, "line_end": 1},
                ],
                "reviewed_clauses": [1, 2, 3],
            }
        }
    )
    result = rental.review(CLAUSES, llm, kb)
    assert set(result.hits) == {"TR02"} and result.rejected == 2
    report = rental.build_report(confirmed, extraction, result, BranchStatus.OK, kb)
    codes = {f.rule_id or f.trap_code for f in report.findings}
    # Cọc 16tr / thuê 4tr = 4 tháng > 3; báo trước 60 > 15 ngày của chủ nhà; 60 > 30 ngày.
    assert codes == {"TR02", "RR01_DEPOSIT_MONTHS", "RR02_NO_REFUND_TERM",
                     "RR03_NOTICE_ASYMMETRY", "RR04_LONG_NOTICE"}  # fmt: skip
    assert report.contract_type == "rental_housing" and report.verdict is Verdict.CAUTION
    assert all(f.type is FindingType.UNFAVORABLE for f in report.findings)  # ADR 0002
    assert all(f.citations for f in report.findings)
    trap = next(f for f in report.findings if f.trap_code == "TR02")
    assert trap.quote.text == "Bên cho thuê được tăng giá thuê bất cứ lúc nào theo giá thị trường."
    s = report.rental
    assert (s.deposit_months, s.upfront_total, s.end_date) == ("4.0", 28_000_000, date(2028, 1, 1))
    assert report.input_hash == confirmed.hash


def test_no_findings_is_safe_only_when_review_finished(kb):
    raw = facts(deposit={"value": "4000000", "line_start": 2, "line_end": 2},
                tenant_notice_days={"value": "15", "line_start": 4, "line_end": 4})  # fmt: skip
    out = rental.extract(CLAUSES, FakeLLM({"RentalRawFacts": raw}), kb)
    confirmed = rental.confirm(
        out, RentalEdits(values={"deposit_refund_days": 7}, reviewed=True), kb, version=1
    )
    empty = rental.ReviewResult(status=BranchStatus.OK)
    assert rental.build_report(confirmed, out, empty, BranchStatus.OK, kb).verdict is Verdict.SAFE
    pending = rental.build_report(confirmed, out, None, BranchStatus.TIMEOUT, kb)
    assert pending.verdict is Verdict.INSUFFICIENT


def test_end_date_clamps_to_month_end():
    assert rental.add_months(date(2027, 1, 31), 1) == date(2027, 2, 28)
    assert rental.add_months(date(2027, 11, 15), 3) == date(2028, 2, 15)
