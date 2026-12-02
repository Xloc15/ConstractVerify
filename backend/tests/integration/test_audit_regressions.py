"""Regression cases from independent audit; synthetic data and no model network calls."""

import json
import threading
from concurrent.futures import Future, ThreadPoolExecutor
from datetime import date
from decimal import Decimal
from types import SimpleNamespace as NS
from unittest.mock import patch

import pytest

from app.contracts.common import Evidence
from app.contracts.enums import BranchStatus, Scope
from app.contracts.errors import AppError
from app.contracts.extraction import Repayment
from app.contracts.finding import Finding
from app.contracts.loan import ConfirmEdits, ConfirmedMoneyItem
from app.modules.aggregate.validate import errors_for
from app.modules.classify.service import run as classify
from app.modules.clause_analysis.service import run_detailed
from app.modules.confirm.schedule import expand
from app.modules.confirm.service import run as confirm
from app.modules.extraction.adapter import convert
from app.modules.extraction.compact_schema import CompactVision
from app.modules.rule_engine.rates import xirr_daily
from app.modules.rule_engine.service import run as calculate
from app.pipeline.orchestrator import Pipeline, fake_clause_llm
from app.platform.storage.sessions import SessionStore


@pytest.mark.parametrize(
    "path,value,text",
    [
        ("fields.principal_stated", 90000000, "Số tiền vay: 10.000.000 đồng."),
        (
            "fields.interest",
            {
                "kind": "rate",
                "rate": "0.99",
                "period": "year",
                "method": "on_initial",
                "base": "principal_stated",
            },
            "Lãi suất 12%/năm.",
        ),
    ],
)
def test_conflicting_literal_is_not_extracted(path, value, text):
    raw = CompactVision(
        title_text=None,
        lender_id_number_present=False,
        borrower_id_number_present=False,
        clauses=[dict(page=1, kind="article", text=text)],
        fields=[
            dict(path=path, value_json=json.dumps(value), clause=1, quote=text, status="found")
        ],
        money_items=[],
        signals=[],
    )
    with pytest.raises(ValueError, match="value_conflict"):
        convert(raw)


def test_changed_anchor_requires_new_schedule(extracted, kb):
    cls = classify(extracted, "individual", kb)
    rule = {
        "rule": {
            "frequency": "month",
            "count": 2,
            "amount_per_installment": 5150000,
            "principal": "installments",
        }
    }
    first = confirm(
        extracted,
        cls,
        ConfirmEdits(
            extraction_id=extracted.extraction_id,
            field_overrides={"fields.disbursement_date": "2026-01-01", "fields.repayment": rule},
            confirmed_derived=["repayment_schedule"],
        ),
        None,
    )
    edits = ConfirmEdits(
        extraction_id=extracted.extraction_id,
        based_on_version=first.version,
        field_overrides={"fields.disbursement_date": "2026-01-15"},
        confirmed_derived=["repayment_schedule"],
    )
    with pytest.raises(AppError, match="CONFIRM_FIELD_INVALID"):
        confirm(extracted, cls, edits, first)
    edits.field_overrides["fields.repayment"] = rule
    second = confirm(extracted, cls, edits, first)
    assert [i.due for i in second.repayment_schedule.items] == [
        date(2026, 2, 15),
        date(2026, 3, 15),
    ]


@pytest.mark.parametrize("first,count", [(date(9999, 12, 1), 1), (date(2026, 1, 1), 10001)])
def test_schedule_domain_errors_are_actionable(first, count):
    repayment = Repayment(
        rule=dict(
            frequency="month", count=count, amount_per_installment=100, principal="installments"
        )
    )
    with pytest.raises(AppError, match="CONFIRM_SCHEDULE_INVALID"):
        expand(repayment, first)


@pytest.mark.parametrize(
    "page,quote",
    [(999, "Bên A có quyền điều chỉnh lãi suất"), (1, None), (1, "quyền điều chỉnh lãi suất")],
)
def test_finding_requires_correct_page_and_meaning(extracted, kb, page, quote):
    extracted.clauses[0].text = "Bên A không có bất kỳ quyền điều chỉnh lãi suất nào."
    f = Finding(
        id="fc1",
        sources=["clause_analysis"],
        type="unfavorable",
        severity="medium",
        trap_code="T09",
        action="ask_lender",
        locations=[Evidence(page=page, clause_id=extracted.clauses[0].id, quote=quote)],
    )
    assert errors_for(f, classify(extracted, "individual", kb), extracted, kb)


def test_unknown_citation_marks_review_partial(extracted, kb):
    c = extracted.clauses[0]
    raw = {
        "findings": [
            dict(
                clause_id=c.id,
                trap_code="T09",
                type="unfavorable",
                quote=c.text,
                legal_chunk_ids=["unknown"],
                short_reason="synthetic",
                confidence=0.9,
            )
        ],
        "reviewed_clause_ids": [c.id for c in extracted.clauses],
    }
    result = run_detailed(
        extracted.clauses,
        classify(extracted, "individual", kb),
        fake_clause_llm(raw),
        kb,
        use_cache=False,
    )
    assert result.partial and result.invalid_items
    assert not result.findings[0].legal_basis


def test_startup_preserves_unowned_data(tmp_path):
    sentinel = tmp_path / "keep.txt"
    sentinel.write_text("keep")
    store = SessionStore(tmp_path, 30)
    assert sentinel.read_text() == "keep"
    assert store.root != tmp_path
    session = store.create()
    generation = session.generation
    store.delete(session.id)
    assert session.deleted and session.generation > generation
    assert sentinel.exists()


def test_retry_old_result_cannot_overwrite_new():
    p = object.__new__(Pipeline)
    session = NS(
        lock=threading.RLock(),
        deleted=False,
        contract_type="loan",
        extraction=NS(),
        classification=NS(scope=Scope.IN_SCOPE, input_hash="classification"),
        confirmed=NS(hash="same"),
        clause_task="old",
        clause_generation=0,
        report=None,
        report_key=None,
        clause_key=None,
        id="synthetic",
        record_timing=lambda *args: None,
    )
    p.store = NS(get=lambda sid: session)
    started = threading.Event()
    release = threading.Event()

    def clause(task):
        if task == "old":
            started.set()
            assert release.wait(5)
        return task, BranchStatus.OK

    p._clause = clause
    p.analyze = lambda e, c, co, f, *rest: (None, None, NS(marker=f))

    def start_clause(s):
        s.clause_task = "new"
        s.clause_generation += 1

    p._start_clause = start_clause
    with ThreadPoolExecutor(max_workers=1) as executor:
        old = executor.submit(p.report, "synthetic")
        assert started.wait(3)
        try:
            assert p.retry_report("synthetic").marker == "new"
        finally:
            release.set()
        with pytest.raises(AppError, match="SESSION_STALE"):
            old.result(timeout=5)
    assert p.report("synthetic").marker == "new"


def test_deleted_extraction_cannot_enqueue(extracted, kb, tmp_path):
    store = SessionStore(tmp_path, 30)
    session = store.create()
    session.page_set = NS(pages=[], total_pages=1)
    p = object.__new__(Pipeline)
    p.store = store
    p.kb = kb
    p.extraction_mode = "real"
    p.vision_llm = object()
    started = threading.Event()
    release = threading.Event()
    jobs = []

    p.extraction_config = None
    p.clause_llm = None

    def extract(*args, **kwargs):
        started.set()
        assert release.wait(5)
        return extracted

    p._start_clause = lambda s: jobs.append(s.id)
    with (
        patch("app.pipeline.orchestrator.extraction_module.run", extract),
        ThreadPoolExecutor(max_workers=1) as executor,
    ):
        future = executor.submit(p.extract, session.id, "individual")
        assert started.wait(3)
        try:
            store.delete(session.id)
        finally:
            release.set()
        with pytest.raises(AppError, match="SESSION_STALE"):
            future.result(timeout=5)
    assert not jobs


def test_combined_uncertainty_is_reported(extracted, kb):
    cls = classify(extracted, "individual", kb)
    loan = confirm(
        extracted,
        cls,
        ConfirmEdits(
            extraction_id=extracted.extraction_id,
            field_overrides={
                "fields.disbursement_date": "2026-01-01",
                "fields.repayment": {"schedule": [{"due": "2027-01-01", "amount": 11900000}]},
            },
        ),
        None,
    )
    fees = tuple(
        ConfirmedMoneyItem(
            id=f"m{i}",
            label="Synthetic",
            amount=300000,
            dates=(date(2027, 1, 1),),
            payer="borrower",
            payee="lender",
            mandatory="yes",
            refundable="unclear",
            deducted_from_disbursement=False,
            timing="periodic",
            source="user_edited",
        )
        for i in (1, 2)
    )
    calc, _ = calculate(loan.model_copy(update={"money_items": fees}), cls, kb)
    assert calc.zone_depends_on
    assert any(s.legal_rate == Decimal(".19") and len(s.refs) == 2 for s in calc.sensitivity)


def test_zero_rate_is_exact_and_sign_independent():
    flows = [(date(2026, 1, 1), -100), (date(2026, 2, 1), 100)]
    assert xirr_daily(flows) == 0
    assert xirr_daily([(d, -a) for d, a in flows]) == 0


def test_private_exception_is_not_logged(caplog):
    task = Future()
    task.set_exception(ValueError("PRIVATE_SENTINEL"))
    p = object.__new__(Pipeline)
    p.clause_timeout_s = 1
    assert p._clause(task)[1] == BranchStatus.ERROR
    assert "PRIVATE_SENTINEL" not in caplog.text


def test_background_queue_is_bounded_and_recovers():
    from app.platform.tasks import BoundedThreadPoolExecutor

    release = threading.Event()
    with BoundedThreadPoolExecutor(max_workers=1, max_pending=0) as executor:
        first = executor.submit(release.wait, 5)
        finished = threading.Event()
        first.add_done_callback(lambda _: finished.set())
        try:
            rejected = executor.submit(lambda: "must not run")
            with pytest.raises(AppError, match="LLM_BUSY"):
                rejected.result()
        finally:
            release.set()
        assert first.result(timeout=5)
        assert finished.wait(5)
        assert executor.submit(lambda: "recovered").result(timeout=5) == "recovered"


def test_llm_cannot_swap_allowed_values_in_headline(pipeline_fixture, kb):
    from app.contracts.session_api import DevAnalyzeRequest
    from app.modules.explain.service import run
    from app.platform.llm.fake import FakeLLM

    result = pipeline_fixture.dev_analyze(DevAnalyzeRequest(case_id="case01_clean"))
    llm = FakeLLM(
        {"HeadlineOutput": {"headline": "Thực nhận 300.000 đồng, tiền lãi 10.000.000 đồng."}}
    )
    trusted = run(result.aggregated, result.calculation, kb, None)
    proposed = run(result.aggregated, result.calculation, kb, llm)
    assert llm.calls
    assert proposed.headline == trusted.headline


def test_session_clause_results_do_not_enter_global_cache(extracted, kb):
    llm = fake_clause_llm(
        {"findings": [], "reviewed_clause_ids": [c.id for c in extracted.clauses]}
    )
    cls = classify(extracted, "individual", kb)
    run_detailed(extracted.clauses, cls, llm, kb)
    run_detailed(extracted.clauses, cls, llm, kb)
    assert len(llm.calls) == 2


def test_refund_without_date_does_not_claim_cash_xirr(extracted, kb):
    cls = classify(extracted, "individual", kb)
    loan = confirm(
        extracted,
        cls,
        ConfirmEdits(
            extraction_id=extracted.extraction_id,
            field_overrides={
                "fields.disbursement_date": "2026-01-01",
                "fields.repayment": {"schedule": [{"due": "2027-01-01", "amount": 11000000}]},
            },
        ),
        None,
    )
    deposit = ConfirmedMoneyItem(
        id="m1",
        label="Refundable deposit",
        amount=2000000,
        dates=(date(2026, 1, 1),),
        payer="borrower",
        payee="lender",
        mandatory="yes",
        refundable="yes",
        deducted_from_disbursement=True,
        timing="at_disbursement",
        source="user_edited",
    )
    loan = loan.model_copy(
        update={
            "money_items": (deposit,),
            "amount_received": loan.amount_received.model_copy(update={"value": 8000000}),
        }
    )
    calc, _ = calculate(loan, cls, kb)
    assert calc.legal_rate.value == Decimal(".1")
    assert calc.economic_rate is None
