"""Mocks test grounding and transport only, not real LLM semantic accuracy."""

from app.contracts.enums import BranchStatus
from app.contracts.loan import ConfirmEdits
from app.contracts.report import Report
from app.modules.aggregate.service import run as aggregate
from app.modules.classify.service import run as classify
from app.modules.clause_analysis.service import run_detailed
from app.modules.confirm.service import run as confirm
from app.modules.explain.service import run as explain
from app.modules.output_guard.service import run as guard
from app.modules.rule_engine.service import run as calculate
from app.platform.llm.fake import FakeLLM


def setup_blank(extracted, kb):
    x = extracted.model_copy(deep=True)
    x.clauses[
        0
    ].text = "Nếu chọn vay vật: trả bằng tiền vào tài khoản bên vay. Trả tài sản khi đến hạn."
    payload = x.model_dump(mode="json")
    for name in type(x.fields).model_fields:
        payload["fields"][name] = {
            "value": None,
            "status": "not_stated",
            "raw_text": None,
            "confidence": None,
            "evidence": None,
        }
    x = type(x).model_validate(payload)
    x.money_items = []
    x.unaccounted_amounts = []
    x.inconsistencies = []
    cls = classify(x, "unknown", kb)
    edits = ConfirmEdits(
        extraction_id=x.extraction_id,
        confirmed_fields=[
            "fields." + n
            for n in [
                "principal_stated",
                "amount_received",
                "disbursement_date",
                "interest",
                "repayment",
            ]
        ],
    )
    loan = confirm(x, cls, edits, None)
    return x, cls, loan


def review_payload(x, quote=None):
    c = x.clauses[0]
    return {
        "findings": [],
        "reviewed_clause_ids": [cl.id for cl in x.clauses],
        "observations": [
            {
                "kind": "unclear_party",
                "evidence": [{"page": c.pages[0], "clause_id": c.id, "quote": quote or c.text}],
                "applicability": [
                    {"page": c.pages[0], "clause_id": c.id, "quote": "Nếu chọn vay vật:"}
                ],
            }
        ],
    }


def report_for(x, cls, loan, detail, kb, status=BranchStatus.OK):
    calc, findings = calculate(loan, cls, kb)
    ag = aggregate(findings, detail, calc, cls, x, kb, clause_status=status)
    return calc, guard(explain(ag, calc, kb, None), ag, calc, loan, kb)


def test_missing_cashflows_keep_conditional_observations_through_report_serialization(
    extracted, kb
):
    x, cls, loan = setup_blank(extracted, kb)
    llm = FakeLLM({"ClauseAnalysisOutput": review_payload(x)}, model="review-blank")
    result = run_detailed(x.clauses, cls, llm, kb)
    calc, report = report_for(x, cls, loan, result, kb)
    saved = Report.model_validate_json(report.model_dump_json())
    assert calc.legal_rate.value is None and report.numbers is None
    assert loan.principal_stated.value is None and loan.amount_received.value is None
    assert saved.observations[0].evidence[0].quote == x.clauses[0].text
    assert saved.observations[0].applicability[0].quote == "Nếu chọn vay vật:"
    assert saved.clause_review.status == "completed_with_findings"
    assert saved.clause_review.scope_needs_verification


def test_invalid_quote_is_rejected_and_review_partial(extracted, kb):
    x, cls, loan = setup_blank(extracted, kb)
    llm = FakeLLM(
        {"ClauseAnalysisOutput": review_payload(x, "Invented statement")}, model="review-bad-quote"
    )
    result = run_detailed(x.clauses, cls, llm, kb)
    _, report = report_for(x, cls, loan, result, kb)
    assert not report.observations
    assert report.clause_review.status == "partial"
    assert report.clause_review.rejected_items == 1


def test_empty_success_requires_explicit_coverage(extracted, kb):
    x, cls, loan = setup_blank(extracted, kb)
    full = {"findings": [], "reviewed_clause_ids": [c.id for c in x.clauses]}
    result = run_detailed(
        x.clauses, cls, FakeLLM({"ClauseAnalysisOutput": full}, model="coverage-full"), kb
    )
    _, report = report_for(x, cls, loan, result, kb)
    assert report.clause_review.status == "completed_no_findings"
    result = run_detailed(
        x.clauses,
        cls,
        FakeLLM({"ClauseAnalysisOutput": {"findings": []}}, model="coverage-absent"),
        kb,
    )
    _, report = report_for(x, cls, loan, result, kb)
    assert report.clause_review.status == "partial"


def test_error_timeout_and_skipped_never_become_success(extracted, kb):
    x, cls, loan = setup_blank(extracted, kb)
    for state in [
        BranchStatus.ERROR,
        BranchStatus.TIMEOUT,
        BranchStatus.SKIPPED,
    ]:
        _, report = report_for(x, cls, loan, None, kb, state)
        assert report.clause_review.status == state.value


def test_ocr_uncertainty_limits_completion(extracted, kb):
    x, cls, loan = setup_blank(extracted, kb)
    x.evidence_review_pages = [1]
    result = run_detailed(
        x.clauses,
        cls,
        FakeLLM({"ClauseAnalysisOutput": review_payload(x)}, model="ocr-limited"),
        kb,
    )
    _, report = report_for(x, cls, loan, result, kb)
    assert report.clause_review.status == "partial"
    assert report.clause_review.evidence_needs_review


def test_observation_line_bounds_and_conditional_text(extracted, kb):
    x, cls, loan = setup_blank(extracted, kb)
    x.clauses[0].text = "Nếu chọn vay vật:\ntrả bằng tiền khi có thỏa thuận."
    payload = review_payload(x)
    payload["observations"][0]["evidence"][0].update(
        quote="do not trust generated quote", line_start=1, line_end=2
    )
    result = run_detailed(
        x.clauses, cls, FakeLLM({"ClauseAnalysisOutput": payload}, model="numbered-evidence"), kb
    )
    assert result.observations[0].evidence[0].quote == x.clauses[0].text
    payload["observations"][0]["evidence"][0]["line_end"] = 99
    result = run_detailed(
        x.clauses, cls, FakeLLM({"ClauseAnalysisOutput": payload}, model="invalid-line-end"), kb
    )
    assert result.invalid_items == 1 and not result.observations


def test_aggregate_rechecks_observation_grounding(extracted, kb):
    from app.contracts.review import ClauseReviewResult, ReviewObservation

    x, cls, loan = setup_blank(extracted, kb)
    detail = ClauseReviewResult(
        observations=[
            ReviewObservation(
                kind="missing_term",
                evidence=[{"page": 1, "clause_id": x.clauses[0].id, "quote": "fabricated"}],
            )
        ],
        reviewed_clause_ids=[c.id for c in x.clauses],
        total_clauses=len(x.clauses),
        partial=False,
    )
    _, report = report_for(x, cls, loan, detail, kb)
    assert not report.observations
    assert report.clause_review.rejected_items == 1
    assert report.clause_review.status == "partial"
