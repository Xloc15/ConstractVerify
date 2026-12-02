from decimal import Decimal

from app.contracts.report import Citation
from app.contracts.session_api import DevAnalyzeRequest
from app.modules.explain.formatting import money, multiple, percent
from app.modules.explain.service import run as explain
from app.modules.output_guard.numbers import tokens, unknown_numbers
from app.modules.output_guard.service import run as guard
from app.modules.output_guard.service import show_multiple


def analyzed(pipeline, case="case02_deduction"):
    return pipeline.dev_analyze(DevAnalyzeRequest(case_id=case))


def test_vietnamese_number_format():
    assert money(10_300_000) == "10.300.000đ"
    assert percent(Decimal("1.140625")) == "114,06%"
    assert percent("0.20") == "20%"
    assert multiple("5.703125") == "5,7"


def test_tokens_skip_legal_refs():
    found = [
        v
        for v, _ in tokens("Điều 468 khoản 1 BLDS 2015, NQ 01/2021/NQ-HĐTP: 114,06% và 10.300.000đ")
    ]
    assert found == [Decimal("114.06"), Decimal("10300000")]


def test_unknown_numbers_with_rounding():
    allowed = {Decimal("114.0625")}
    assert unknown_numbers("khoảng 114,06%", allowed) == []
    assert unknown_numbers("khoảng 114,1%", allowed) == []
    assert unknown_numbers("khoảng 115%", allowed) == [Decimal("115")]


def test_guard_replaces_invented_number_and_bad_citation(pipeline_fixture, kb):
    result = analyzed(pipeline_fixture)
    draft = explain(result.aggregated, result.calculation, kb, None)
    first = draft.findings[0]
    tampered = first.model_copy(
        update={
            "impact": "Lãi thực 999%/năm.",
            "citations": first.citations + [Citation(chunk_id="bia-d1", label="Luật bịa", url="x")],
            "explanation": "Bên cho vay chắc chắn phạm tội.",
        }
    )
    draft = draft.model_copy(
        update={"headline": "Lãi 777%!", "findings": [tampered, *draft.findings[1:]]}
    )
    confirmed = pipeline_fixture.catalog.load("case02_deduction", "confirmed.json")
    from app.contracts.loan import ConfirmedLoanInfo

    report = guard(
        draft,
        result.aggregated,
        result.calculation,
        ConfirmedLoanInfo.model_validate(confirmed),
        kb,
    )
    assert report.headline == kb.templates.verdicts.fallback_headlines["high_risk"]
    finding = report.findings[0]
    assert "999" not in finding.impact and "phạm tội" not in finding.explanation
    assert all(c.chunk_id in kb.chunks for c in finding.citations)
    assert kb.templates.verdicts.advisor_hint in report.disclaimer


def test_template_report_passes_guard_unchanged(pipeline_fixture, kb, caplog):
    for case in (
        "case02_deduction",
        "case07_refundable_unclear",
        "case09_unfavorable_terms",
        "case10_app_daily_fraud",
    ):
        with caplog.at_level("WARNING", logger="app.modules.output_guard.service"):
            analyzed(pipeline_fixture, case)
        assert not [r for r in caplog.records if "output_guard" in r.getMessage()], case


def test_llm_headline_is_checked(pipeline_fixture, kb):
    from app.platform.llm.fake import FakeLLM

    result = analyzed(pipeline_fixture)
    llm = FakeLLM({"HeadlineOutput": {"headline": "Lãi thực tới 300%/năm, rất nguy hiểm."}})
    draft = explain(result.aggregated, result.calculation, kb, llm)
    assert "300%" not in draft.headline
    assert llm.calls  # Optional provider remains wired; semantic rewrites are rejected.
    from app.contracts.loan import ConfirmedLoanInfo

    confirmed = ConfirmedLoanInfo.model_validate(
        pipeline_fixture.catalog.load("case02_deduction", "confirmed.json")
    )
    report = guard(draft, result.aggregated, result.calculation, confirmed, kb)
    assert "300%" not in report.headline


def test_show_multiple_threshold(kb):
    """Design.md D15: ngưỡng lấy từ product_rules.yaml, so trên Decimal, null → False."""
    assert kb.display.show_multiple_min == Decimal("2")
    assert show_multiple(Decimal("2"), kb) is True
    assert show_multiple(Decimal("1.999"), kb) is False
    assert show_multiple(Decimal("5.703125"), kb) is True
    assert show_multiple(None, kb) is False


def test_report_numbers_carry_show_multiple(pipeline_fixture):
    """case03_daily (caution): cờ phải khớp với cap_multiple của chính báo cáo."""
    for case in ("case02_deduction", "case03_daily", "case01_clean"):
        report = analyzed(pipeline_fixture, case).report
        if report.numbers is None:
            continue
        cap = report.numbers.cap_multiple
        assert report.numbers.show_multiple is (cap is not None and cap >= Decimal("2")), case
