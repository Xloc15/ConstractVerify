import pytest

from app.contracts.classification import Classification
from app.contracts.errors import AppError
from app.modules.clause_analysis.retriever import chunks_for, traps_for
from app.modules.clause_analysis.service import run
from app.platform.llm.fake import FakeLLM


def classification(kind="individual", scope="in_scope"):
    return Classification(
        document_kind="loan_contract",
        lender_kind_user=kind,
        lender_kind=kind,
        scope=scope,
        rule_set=None if scope == "out_of_scope" else "civil_loan",
        conflict=False,
        reason_codes=("USER_CHOICE",),
        input_hash="sha256:t",
    )


def test_retriever_filters_by_lender_and_topic(kb):
    pawn = traps_for(classification("pawn_shop"), kb)
    assert "T12" not in {t.code for t in pawn} and len(pawn) == 13
    chunks = chunks_for(classification(), traps_for(classification(), kb), kb)
    assert chunks and all("civil_loan" in c.pham_vi for c in chunks)


def test_prompt_has_only_given_ids_and_no_llm_for_out_of_scope(extracted, kb):
    llm = FakeLLM({"ClauseAnalysisOutput": {"findings": []}}, model="t1")
    assert run(extracted.clauses, classification(scope="out_of_scope"), llm, kb) == []
    run(extracted.clauses, classification(), llm, kb)
    (call,) = llm.calls
    assert '"clause_id": "c1"' in call["prompt"] and "blds2015-d468-k1" in call["prompt"]
    assert call["images"] == []


def test_retry_once_then_error(extracted, kb):
    llm = FakeLLM({"ClauseAnalysisOutput": {"findings": [{"bad": 1}]}}, model="t2")
    with pytest.raises(AppError, match="CLAUSE_ANALYSIS_SCHEMA_INVALID"):
        run(extracted.clauses, classification(), llm, kb)
    assert len(llm.calls) == 2 and llm.calls[1]["feedback"]


def test_cache_by_clauses_and_classification(extracted, kb):
    raw = {
        "clause_id": "c1",
        "trap_code": "T99",
        "type": "unfavorable",
        "quote": "Gốc",
        "short_reason": "x",
        "confidence": 0.5,
    }
    llm = FakeLLM({"ClauseAnalysisOutput": {"findings": [raw]}}, model="t3")
    assert run(extracted.clauses, classification(), llm, kb) == []  # T99 ngoài danh mục: bỏ
    run(extracted.clauses, classification(), llm, kb)
    assert len(llm.calls) == 1
    run(extracted.clauses, classification("pawn_shop"), llm, kb)
    assert len(llm.calls) == 2
