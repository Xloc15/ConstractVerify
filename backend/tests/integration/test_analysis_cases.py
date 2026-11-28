"""Chạy mọi case trong fixtures/cases qua luồng phân tích, so với
expected_analysis.json (viết tay)."""

import json
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from pathlib import Path

import pytest

from app.contracts.session_api import DevAnalyzeRequest
from app.pipeline.fixtures import FixtureCatalog
from app.pipeline.orchestrator import Pipeline
from app.platform.storage.sessions import SessionStore

CASES = Path(__file__).parents[1] / "fixtures/cases"
CASE_IDS = sorted(p.name for p in CASES.iterdir() if (p / "expected_analysis.json").is_file())


@pytest.fixture(scope="module")
def pipeline(tmp_path_factory, request):
    from app.platform.knowledge.loader import load_knowledge

    root = Path(__file__).resolve().parents[3] / "knowledge"
    executor = ThreadPoolExecutor(max_workers=2)
    request.addfinalizer(executor.shutdown)
    return Pipeline(
        kb=load_knowledge(root),
        store=SessionStore(tmp_path_factory.mktemp("sessions"), 30),
        executor=executor,
        catalog=FixtureCatalog(CASES),
    )


def test_every_case_has_expected():
    assert len(CASE_IDS) >= 12


@pytest.mark.parametrize("case_id", CASE_IDS)
def test_case_matches_expected(pipeline, case_id):
    result = pipeline.dev_analyze(DevAnalyzeRequest(case_id=case_id))
    assert result.mismatches == [], result.mismatches
    report = result.report
    # Bất biến chung của mọi báo cáo.
    assert report.disclaimer
    assert [f.id for f in report.findings] == [f.id for f in result.aggregated.findings]
    if result.calculation is not None:
        assert report.input_hash == result.calculation.input_hash


def test_cost_items_add_up(pipeline):
    for case_id in CASE_IDS:
        calc = pipeline.dev_analyze(DevAnalyzeRequest(case_id=case_id)).calculation
        if calc is None or calc.legal_rate.value is None:
            continue
        assert sum(c.amount_total for c in calc.cost_items) == calc.total_cost, case_id
        assert sum(c.amount for c in calc.cashflows) == calc.total_cost, case_id


def test_sensitivity_case07(pipeline):
    calc = pipeline.dev_analyze(DevAnalyzeRequest(case_id="case07_refundable_unclear")).calculation
    (alt,) = calc.sensitivity
    assert alt.rate_zone == "within_cap" and alt.legal_rate.quantize(Decimal("0.0001")) == Decimal(
        "0.1203"
    )
    report = pipeline.dev_analyze(DevAnalyzeRequest(case_id="case07_refundable_unclear")).report
    assert any("tiền giữ chỗ" in q and "trả lại" in q for q in report.questions_for_lender)


def test_quote_forgery_is_downgraded_not_deleted(pipeline):
    result = pipeline.dev_analyze(DevAnalyzeRequest(case_id="case10_app_daily_fraud"))
    forged = [f for f in result.aggregated.findings if f.trap_code == "T01"]
    assert forged and forged[0].type == "insufficient_basis"
    assert forged[0].original_type == "unfavorable"
    assert "quote_not_substring" in forged[0].validation_errors
    t05 = next(f for f in result.aggregated.findings if f.trap_code == "T05")
    assert t05.legal_basis == ["blds2015-d468-k1"]  # chunk ngoài danh sách bị bỏ


def test_conflict_with_calc_case08(pipeline):
    result = pipeline.dev_analyze(DevAnalyzeRequest(case_id="case08_third_party_fee"))
    t14 = next(f for f in result.aggregated.findings if f.trap_code == "T14")
    assert "conflict_with_calc" in t14.validation_errors


def test_clause_type_clamped_to_max_type(pipeline):
    result = pipeline.dev_analyze(DevAnalyzeRequest(case_id="case09_unfavorable_terms"))
    t11 = next(f for f in result.aggregated.findings if f.trap_code == "T11")
    assert t11.type == "unfavorable"  # LLM trả fraud_signal, max_type=unfavorable


def test_changing_lender_to_credit_institution_is_out_of_scope(pipeline):
    result = pipeline.dev_analyze(
        DevAnalyzeRequest(case_id="case02_deduction", lender_kind="credit_institution")
    )
    assert result.report.verdict_reason_code == "OUT_OF_SCOPE_CREDIT_INSTITUTION"
    assert result.report.numbers is None and result.calculation is None


def test_expected_files_are_valid_json():
    for case_id in CASE_IDS:
        json.loads((CASES / case_id / "expected_analysis.json").read_text(encoding="utf-8"))
