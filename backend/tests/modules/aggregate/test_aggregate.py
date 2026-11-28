from pathlib import Path

from app.contracts.calc import CalculationResult
from app.contracts.classification import Classification
from app.contracts.common import Evidence
from app.contracts.extraction import ExtractionResult
from app.contracts.finding import Finding
from app.modules.aggregate.service import run

CASE = Path(__file__).parents[2] / "fixtures/cases/case09_unfavorable_terms"


def objects():
    extraction = ExtractionResult.model_validate_json((CASE / "extraction.json").read_text("utf-8"))
    classification = Classification.model_validate_json(
        (CASE / "classification.json").read_text("utf-8")
    )
    calc = CalculationResult(
        input_hash="sha256:x",
        status="ok",
        total_paid=1,
        total_cost=0,
        legal_rate={"value": "0.12", "formula_id": "f", "day_count": "actual/365"},
        rate_zone="within_cap",
    )
    return extraction, classification, calc


def clause_finding(fid, trap, quote, clause="c5", kind="unfavorable", chunks=()):
    return Finding(
        id=fid,
        sources=["clause_analysis"],
        type=kind,
        severity="medium",
        trap_code=trap,
        locations=[Evidence(page=1, clause_id=clause, quote=quote)],
        legal_basis=list(chunks),
        action="ask_lender",
    )


def test_negation_cut_is_detected(kb):
    extraction, classification, calc = objects()
    cut = clause_finding("fc1", "T08", "được trả nợ trước hạn.", clause="c4")
    result = run([], [cut], calc, classification, extraction, kb)
    (finding,) = result.findings
    assert finding.type == "insufficient_basis" and "negation_changed" in finding.validation_errors


def test_whitespace_normalized_quote_passes(kb):
    extraction, classification, calc = objects()
    spaced = clause_finding("fc1", "T09", "Bên A  có quyền\nđiều chỉnh lãi suất")
    (finding,) = run([], [spaced], calc, classification, extraction, kb).findings
    assert finding.type == "unfavorable" and not finding.validation_errors


def test_unknown_chunk_and_clause(kb):
    extraction, classification, calc = objects()
    bad = [
        clause_finding("fc1", "T09", "x", clause="c99"),
        clause_finding("fc2", "T11", "Bên A được liên hệ người thân", chunks=["nope"]),
    ]
    result = run([], bad, calc, classification, extraction, kb)
    errors = {f.id: f.validation_errors for f in result.findings}
    assert errors == {"fc1": ["clause_not_found"], "fc2": ["chunk_not_found"]}
    assert result.verdict == "safe"  # finding bị hạ không kéo kết luận lên ⚠️


def test_dedupe_same_trap_same_clause(kb):
    extraction, classification, calc = objects()
    a = clause_finding("fc1", "T09", "Bên A có quyền điều chỉnh lãi suất")
    b = clause_finding("fc2", "T09", "mà không cần báo trước", chunks=["bvqlntd2023-d25"])
    (merged,) = run([], [a, b], calc, classification, extraction, kb).findings
    assert len(merged.locations) == 2 and merged.legal_basis == ["bvqlntd2023-d25"]


def test_clause_branch_error_is_insufficient(kb):
    extraction, classification, calc = objects()
    result = run([], None, calc, classification, extraction, kb)
    assert result.verdict == "insufficient" and result.verdict_reason_code == "BRANCH_ERROR"
    assert result.branch_status.clause_analysis == "error"
    assert result.coverage.traps_checked == 0


def test_fraud_signal_beats_missing_branch(kb):
    """NFR-6: 🚨 đứng trước nhánh lỗi."""
    extraction, classification, calc = objects()
    fraud = Finding(
        id="fr1",
        sources=["rule_engine"],
        type="fraud_signal",
        severity="high",
        rule_id="R-CRIMINAL-MULT",
        action="do_not_sign",
    )
    result = run([fraud], None, calc, classification, extraction, kb)
    assert result.verdict == "high_risk"
