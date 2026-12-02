"""Cửa vào duy nhất của module `aggregate` (người làm: Lộc).

Chữ ký hàm: docs/ConstractVerify_Phan_cong.md §3.2, có một nới lỏng: `calc` là `None` khi
hợp đồng out_of_scope (pipeline vẫn gọi aggregate để ra kết luận ❓ OUT_OF_SCOPE_*).
`clause_findings=None` nghĩa là nhánh clause_analysis lỗi/timeout; trạng thái cụ thể truyền
qua `clause_status`. Không tạo finding mới, không đổi con số.
"""

from app.contracts.calc import CalculationResult
from app.contracts.classification import Classification
from app.contracts.enums import (
    BranchStatus,
    FindingType,
    RateZone,
    Scope,
    Severity,
    ValidationErrorCode,
    Verdict,
)
from app.contracts.extraction import ExtractionResult
from app.contracts.finding import Finding, TraceStep
from app.contracts.report import AggregatedResult, BranchStatuses, Coverage, SkippedTrap
from app.contracts.review import ClauseReviewResult, ReviewSummary
from app.contracts.source_text import has_placeholder, meaningful
from app.platform.knowledge.models import KnowledgeBase

from .validate import RANK, downgrade, errors_for

SEVERITY = {Severity.HIGH: 0, Severity.MEDIUM: 1, Severity.LOW: 2}
TYPE_ORDER = {
    FindingType.FRAUD_SIGNAL: 0,
    FindingType.LEGAL_RISK: 1,
    FindingType.UNFAVORABLE: 2,
    FindingType.INSUFFICIENT_BASIS: 3,
}
OUT_OF_SCOPE_CODES = {
    "NOT_A_LOAN": "OUT_OF_SCOPE_NOT_A_LOAN",
    "UNSUPPORTED_CURRENCY": "OUT_OF_SCOPE_UNSUPPORTED_CURRENCY",
    "CREDIT_INSTITUTION": "OUT_OF_SCOPE_CREDIT_INSTITUTION",
}
RATE_REASON = {
    RateZone.CRIMINAL_LEVEL: "RATE_CRIMINAL_LEVEL",
    RateZone.NEAR_CRIMINAL: "RATE_NEAR_CRIMINAL",
    RateZone.ABOVE_CAP: "RATE_ABOVE_CAP",
    RateZone.NEAR_CAP_ABOVE: "RATE_NEAR_CAP_ABOVE",
}


def _merge(findings: list[Finding], kb: KnowledgeBase) -> list[Finding]:
    """Cùng trap_code VÀ chung ít nhất một clause_id → gộp. Không có trap_code thì không gộp.

    Finding của rule_engine (không có locations) gộp với finding cùng trap_code của nhánh kia.
    """
    merged: list[Finding] = []
    for finding in findings:
        target = None
        if finding.trap_code:
            mine = {loc.clause_id for loc in finding.locations}
            for other in merged:
                # Không gộp finding đã bị hạ với finding hợp lệ: giữ lỗi kiểm chứng hiển thị riêng.
                if other.trap_code != finding.trap_code or bool(other.validation_errors) != bool(
                    finding.validation_errors
                ):
                    continue
                theirs = {loc.clause_id for loc in other.locations}
                if mine & theirs or not mine or not theirs:
                    target = other
                    break
        if target is None:
            merged.append(finding)
            continue
        trap = kb.traps.get(finding.trap_code)
        best = max(target.type, finding.type, key=RANK.__getitem__)
        if trap and RANK[best] > RANK[trap.max_type]:
            best = trap.max_type
        demoted = best is FindingType.INSUFFICIENT_BASIS
        merged[merged.index(target)] = target.model_copy(
            update={
                "sources": list(dict.fromkeys(target.sources + finding.sources)),
                "type": best,
                "severity": min(target.severity, finding.severity, key=SEVERITY.__getitem__),
                "rule_id": target.rule_id or finding.rule_id,
                "locations": target.locations
                + [x for x in finding.locations if x not in target.locations],
                "legal_basis": list(dict.fromkeys(target.legal_basis + finding.legal_basis)),
                "calc_refs": list(dict.fromkeys(target.calc_refs + finding.calc_refs)),
                "params": {**finding.params, **target.params},
                "trace": target.trace
                + [
                    TraceStep(
                        code="MERGED",
                        params={"with": finding.id, "sources": ",".join(finding.sources)},
                    )
                ]
                + finding.trace,
                # Một nguồn qua kiểm chứng thì finding gộp giữ loại đó (original_type chỉ có
                # khi bị hạ, Data_Contracts §9.1).
                "original_type": (target.original_type or finding.original_type)
                if demoted
                else None,
                "validation_errors": list(
                    dict.fromkeys(target.validation_errors + finding.validation_errors)
                )
                if demoted
                else [],
            }
        )
    return merged


def _coverage(
    classification, clause_status: BranchStatus, kb: KnowledgeBase, *, partial=False
) -> Coverage:
    skipped = []
    for trap in kb.traps.values():
        if classification.lender_kind not in trap.applies_to:
            skipped.append(SkippedTrap(trap_code=trap.code, reason="not_applicable_lender_kind"))
        elif partial:
            skipped.append(SkippedTrap(trap_code=trap.code, reason="clause_review_partial"))
        elif clause_status is not BranchStatus.OK:
            skipped.append(
                SkippedTrap(trap_code=trap.code, reason=f"clause_analysis_{clause_status}")
            )
    total = len(kb.traps)
    return Coverage(traps_checked=total - len(skipped), traps_total=total, skipped=skipped)


def run(
    rule_findings: list[Finding],
    clause_findings: ClauseReviewResult | list[Finding] | None,
    calc: CalculationResult | None,
    classification: Classification,
    extraction: ExtractionResult,
    kb: KnowledgeBase,
    clause_status: BranchStatus | None = None,
) -> AggregatedResult:
    if classification.scope is Scope.OUT_OF_SCOPE or calc is None:
        code = next(
            (OUT_OF_SCOPE_CODES[c] for c in classification.reason_codes if c in OUT_OF_SCOPE_CODES),
            "OUT_OF_SCOPE_OTHER",
        )
        return AggregatedResult(
            input_hash=classification.input_hash,
            verdict=Verdict.INSUFFICIENT,
            verdict_reason_code=code,
            clause_review=ReviewSummary(status="skipped", total_clauses=len(extraction.clauses)),
            coverage=Coverage(
                traps_checked=0,
                traps_total=len(kb.traps),
                skipped=[SkippedTrap(trap_code=t, reason="out_of_scope") for t in kb.traps],
            ),
            branch_status=BranchStatuses(
                rule_engine=BranchStatus.SKIPPED, clause_analysis=BranchStatus.SKIPPED
            ),
        )

    detail = clause_findings if isinstance(clause_findings, ClauseReviewResult) else None
    if detail is not None:
        # Final boundary: independently validate every public observation's source.
        clauses = {c.id: c for c in extraction.clauses}
        observations = [
            note
            for note in detail.observations
            if (
                note.kind not in {"template_blank", "missing_term"}
                or any(has_placeholder(e.quote or "") for e in note.evidence)
            )
            and all(
                loc.clause_id in clauses
                and loc.page in clauses[loc.clause_id].pages
                and meaningful(loc.quote)
                and loc.quote in clauses[loc.clause_id].text
                for loc in note.evidence + note.applicability
            )
        ]
        rejected = len(detail.observations) - len(observations)
        detail = detail.model_copy(
            update={
                "observations": observations,
                "invalid_items": detail.invalid_items + rejected,
                "partial": detail.partial or bool(rejected),
            }
        )
        clause_findings = detail.findings
    if clause_status is None:
        clause_status = BranchStatus.OK if clause_findings is not None else BranchStatus.ERROR
    rule_status = BranchStatus.ERROR if calc.status == "error" else BranchStatus.OK

    checked = [downgrade(f, errors_for(f, classification, extraction, kb)) for f in rule_findings]
    for finding in clause_findings or []:
        finding = downgrade(finding, errors_for(finding, classification, extraction, kb))
        trap = kb.traps.get(finding.trap_code or "")
        # Xung đột: bẫy nói về mức lãi mà code tính ra trong ngưỡng → số của rule_engine thắng.
        if (
            trap is not None
            and trap.rate_related
            and calc.rate_zone in (RateZone.WITHIN_CAP, RateZone.NEAR_CAP_BELOW)
        ):
            finding = downgrade(finding, [ValidationErrorCode.CONFLICT_WITH_CALC])
        checked.append(finding)

    findings = _merge(checked, kb)
    # Gộp xong thì đánh lại id theo nguồn chính, giữ id duy nhất.
    findings.sort(key=lambda f: (SEVERITY[f.severity], TYPE_ORDER[f.type], f.id))

    types = {f.type for f in findings}
    params = {}
    if calc.legal_rate.value is not None:
        params = {
            "legal_rate": str(calc.legal_rate.value),
            "cap_multiple_x": str(calc.cap_multiple),
        }
    if FindingType.FRAUD_SIGNAL in types:
        verdict = Verdict.HIGH_RISK
        rate_fraud = any(
            f.type is FindingType.FRAUD_SIGNAL and f.rule_id == "R-CRIMINAL-MULT" for f in findings
        )
        reason = "RATE_CRIMINAL_LEVEL" if rate_fraud else "FRAUD_SIGNAL"
    elif (
        BranchStatus.ERROR in (rule_status, clause_status) or clause_status is BranchStatus.TIMEOUT
    ):
        verdict, reason = Verdict.INSUFFICIENT, "BRANCH_ERROR"
    elif calc.rate_zone is RateZone.UNKNOWN:
        verdict, reason = Verdict.INSUFFICIENT, "RATE_UNKNOWN"
    elif types & {FindingType.LEGAL_RISK, FindingType.UNFAVORABLE}:
        verdict = Verdict.CAUTION
        if calc.zone_depends_on and calc.rate_zone in RATE_REASON:
            reason = "RATE_DEPENDS_ON_ASSUMPTION"
        elif calc.rate_zone is RateZone.CRIMINAL_LEVEL:
            # Lãi ≥ ngưỡng nhưng bị hạ mức (needs_verification): không dùng câu "Không nên ký".
            reason = "RATE_VERY_HIGH_NEEDS_VERIFICATION"
        elif calc.rate_zone in RATE_REASON:
            reason = RATE_REASON[calc.rate_zone]
        elif FindingType.LEGAL_RISK in types:
            reason = "LEGAL_RISK"
        else:
            reason = "UNFAVORABLE_TERMS"
    else:
        verdict = Verdict.SAFE
        reason = "SAFE_NEAR_CAP" if calc.rate_zone is RateZone.NEAR_CAP_BELOW else "SAFE"

    if reason in ("SAFE", "SAFE_NEAR_CAP", "RATE_ABOVE_CAP", "RATE_NEAR_CAP_ABOVE"):
        params["cap_rate"] = str(
            kb.rule_set(classification.rule_set.value).rule("R-RATE-CAP").param("max_annual_rate")
        )
    successful = clause_status is BranchStatus.OK
    invalid_findings = sum(
        bool(f.validation_errors) for f in checked if "clause_analysis" in f.sources
    )
    partial = (
        detail is None
        or detail.partial
        or bool(invalid_findings)
        or bool(extraction.evidence_review_pages)
        or bool(extraction.recovery_issues)
    )
    review = ReviewSummary(
        status=(
            "partial"
            if partial
            else "completed_with_findings"
            if detail.findings or detail.observations
            else "completed_no_findings"
        )
        if successful
        else clause_status.value,
        reviewed_clauses=len(detail.reviewed_clause_ids) if detail else 0,
        total_clauses=len(extraction.clauses),
        findings_count=len(clause_findings or []),
        observations_count=len(detail.observations) if detail else 0,
        rejected_items=(detail.invalid_items if detail else 0) + invalid_findings,
        pages_read=[p.page for p in extraction.page_readings],
        pages_sent=sorted(
            {
                p
                for c in extraction.clauses
                if detail and c.id in detail.sent_clause_ids
                for p in c.pages
            }
        ),
        pages_reviewed=sorted(
            {
                p
                for c in extraction.clauses
                if detail and c.id in detail.reviewed_clause_ids
                for p in c.pages
            }
        ),
        source_pages=[
            p.model_dump(exclude={"raw_text", "uncertain_lines"}) for p in extraction.page_readings
        ],
        scope_needs_verification=classification.scope is Scope.NEEDS_VERIFICATION,
        evidence_needs_review=bool(extraction.evidence_review_pages or extraction.recovery_issues),
    )
    # A limited analysis cannot certify a safe contract. Legacy list callers retain
    # their established result, but the public detailed pipeline supplies coverage.
    if (detail is not None or extraction.recovery_issues) and partial and verdict is Verdict.SAFE:
        verdict, reason, params = Verdict.INSUFFICIENT, "REVIEW_PARTIAL", {}
    # Ghi chú đã qua kiểm chứng nguồn (ô trống, lựa chọn chưa chốt, chi phí có điều kiện…) là
    # điểm người dùng phải hỏi lại trước khi ký: không được kết luận "an toàn" bên cạnh chúng.
    if verdict is Verdict.SAFE and detail is not None and detail.observations:
        verdict, reason, params = Verdict.CAUTION, "NEEDS_CLARIFICATION", {}
    return AggregatedResult(
        clause_review=review,
        observations=detail.observations if detail else [],
        input_hash=calc.input_hash,
        verdict=verdict,
        verdict_reason_code=reason,
        verdict_reason_params=params,
        findings=findings,
        coverage=_coverage(
            classification, clause_status, kb, partial=detail is not None and partial
        ),
        branch_status=BranchStatuses(rule_engine=rule_status, clause_analysis=clause_status),
    )
