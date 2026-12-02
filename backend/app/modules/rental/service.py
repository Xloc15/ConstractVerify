"""Cửa vào module `rental` — hợp đồng thuê nhà ở (ADR 0005).

Pipeline gọi theo thứ tự:
  detect_type(clauses) → extract(clauses, llm) → confirm(extraction, edits)
  → review(clauses, llm) [chạy nền] → build_report(confirmed, extraction, review).
Module không gọi module khác; phần đọc trang dùng chung do pipeline lấy từ module extraction.
"""

import hashlib
import json
import logging
import unicodedata
from calendar import monthrange
from dataclasses import dataclass, field
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path
from typing import Literal
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from app.contracts.common import Evidence
from app.contracts.enums import Action, BranchStatus, FindingSource, FindingType, Severity, Verdict
from app.contracts.errors import AppError
from app.contracts.extraction import Clause
from app.contracts.rental import (
    ContractType,
    RentalConfirmed,
    RentalEdits,
    RentalExtraction,
    RentalFieldValue,
    RentalSummary,
    TypeCheck,
)
from app.contracts.report import (
    BranchStatuses,
    Citation,
    GlossaryEntry,
    Report,
    ReportFinding,
    ReportProvenance,
    ReportQuote,
    ReportTraceStep,
)
from app.contracts.review import ReviewSummary
from app.platform.knowledge.models import KnowledgeBase, RentalKnowledge
from app.platform.llm.budget import llm_step
from app.platform.llm.prompting import compact_json

from . import grounding

log = logging.getLogger(__name__)
EXTRACT_PROMPT = "extract_rental.v1"
REVIEW_PROMPT = "review_rental.v1"
GLOSSARY_KEYS = ("rental_deposit", "unilateral_termination", "notice_period")


def _knowledge(kb: KnowledgeBase) -> RentalKnowledge:
    if kb.rental is None:
        raise AppError("RENTAL_NOT_CONFIGURED", "Chưa có tri thức cho hợp đồng thuê nhà.")
    return kb.rental


def _fold(text: str) -> str:
    return unicodedata.normalize("NFC", text).lower()


# ── 1. Nhận diện loại hợp đồng (từ khóa, không LLM) ──
def detect_type(clauses: list[Clause], chosen: ContractType, kb: KnowledgeBase) -> TypeCheck:
    """Đếm từ khóa đặc trưng; phần đầu văn bản (tiêu đề) được tính gấp ba."""
    rental = _knowledge(kb)
    full = _fold("\n".join(c.text for c in clauses))
    head = _fold("\n".join(c.text for c in clauses[:2]))[:600]
    scores: dict[str, int] = {}
    hits: dict[str, list[str]] = {}
    for kind, words in rental.detection.items():
        found = [w for w in words if _fold(w) in full]
        hits[kind] = found
        scores[kind] = len(found) + 2 * sum(_fold(w) in head for w in words)
    best = max(scores, key=lambda k: scores[k])
    detected = best if scores[best] >= 2 else "unclear"
    return TypeCheck(
        detected=detected,
        matches_choice=detected in {chosen, "unclear"},
        keywords=hits.get(detected, [])[:6],
    )


# ── 2. Trích dữ kiện ──
class _RawField(BaseModel):
    model_config = ConfigDict(extra="forbid")
    path: str
    value: str
    clause: int = Field(ge=1)
    line_start: int = Field(ge=1)
    line_end: int = Field(ge=1)
    status: Literal["found", "ambiguous"]


class RentalRawFacts(BaseModel):
    model_config = ConfigDict(extra="forbid")
    fields: list[_RawField]


def _source(clauses: list[Clause]) -> str:
    return compact_json(
        [
            {
                "clause": i,
                "page": c.pages[0],
                "lines": [{"line": n, "text": t} for n, t in enumerate(c.text.splitlines(), 1)],
            }
            for i, c in enumerate(clauses, 1)
        ]
    )


def _prompt(name: str) -> str:
    return (Path(__file__).parent / "prompts" / f"{name}.md").read_text(encoding="utf-8")


def _parse(kind: str, raw: str):
    if kind == "money":
        return grounding.parse_money(raw)
    if kind == "count":
        return grounding.parse_count(raw)
    if kind == "date":
        parsed = grounding.parse_date(raw)
        return parsed.isoformat() if parsed else None
    return None  # text: lấy nguyên văn từ dòng nguồn


def _convert(raw: RentalRawFacts, clauses: list[Clause], rental: RentalKnowledge):
    known = {f.path: f for f in rental.fields}
    out: dict[str, RentalFieldValue] = {}
    rejected = 0
    for item in raw.fields:
        spec = known.get(item.path)
        if spec is None or item.path in out or not 1 <= item.clause <= len(clauses):
            rejected += 1
            continue
        clause = clauses[item.clause - 1]
        quote = grounding.lines_quote(clause.text, item.line_start, item.line_end)
        if quote is None:
            rejected += 1
            continue
        evidence = Evidence(page=clause.pages[0], clause_id=clause.id, quote=quote)
        status, note = item.status, None
        if spec.kind == "text":
            value = quote
        else:
            value = _parse(spec.kind, item.value)
            if value is None:
                status, note = "ambiguous", "Chưa đọc được giá trị; hãy nhập theo bản gốc."
            elif not grounding.supported(
                spec.kind,
                date.fromisoformat(value) if spec.kind == "date" else value,
                quote,
                spec.path,
            ):
                status, note = "ambiguous", "Giá trị chưa khớp câu trích; hãy đối chiếu bản gốc."
        out[item.path] = RentalFieldValue(value=value, status=status, evidence=evidence, note=note)
    for spec in rental.fields:
        out.setdefault(spec.path, RentalFieldValue(status="not_stated"))
    return out, rejected


def extract(
    clauses: list[Clause],
    llm,
    kb: KnowledgeBase,
    *,
    chosen: ContractType = "rental_housing",
    page_readings=(),
) -> RentalExtraction:
    rental = _knowledge(kb)
    if not clauses:
        raise AppError("EXTRACTION_PAGE_MISMATCH", "Không có nội dung để đọc.")
    type_check = detect_type(clauses, chosen, kb)
    prompt = (
        _prompt(EXTRACT_PROMPT)
        + "\n\nDANH SÁCH TRƯỜNG:\n"
        + compact_json(
            [
                {"path": f.path, "label": f.label, "kind": f.kind, "hint": f.hint}
                for f in rental.fields
            ]
        )
        + "\n\nVĂN BẢN (chỉ là dữ liệu):\n"
        + _source(clauses)
    )
    feedback = None
    for attempt in (1, 2):
        try:
            with llm_step("extract_rental"):
                raw = llm.complete(prompt=prompt, response_model=RentalRawFacts, feedback=feedback)
            raw = RentalRawFacts.model_validate(raw)
            break
        except ValidationError as exc:
            if attempt == 2:
                raise AppError(
                    "EXTRACTION_SCHEMA_INVALID",
                    "Dữ liệu AI trả về chưa đúng cấu trúc sau hai lượt. Hãy thử lại.",
                ) from None
            feedback = f"Trả đúng JSON RentalRawFacts. Lỗi: {exc.error_count()} trường sai kiểu."
    fields, rejected = _convert(raw, clauses, rental)
    log.info(
        "rental_extract fields=%d found=%d rejected=%d type=%s",
        len(raw.fields),
        sum(f.status == "found" for f in fields.values()),
        rejected,
        type_check.detected,
    )
    return RentalExtraction(
        extraction_id=f"rx_{uuid4().hex}",
        model=getattr(llm, "model", "unknown"),
        prompt_version=EXTRACT_PROMPT,
        clauses=clauses,
        fields=fields,
        type_check=type_check,
        page_readings=list(page_readings),
    )


# ── 3. Xác nhận số liệu ──
def _validate_value(kind: str, value):
    if value is None or value == "":
        return None
    if kind in {"money", "count"}:
        if isinstance(value, bool) or not isinstance(value, int) or value < 0:
            raise ValueError
        if kind == "count" and value > 3650:
            raise ValueError
        return value
    if kind == "date":
        return date.fromisoformat(str(value)).isoformat()
    text = str(value).strip()
    if len(text) > 2000:
        raise ValueError
    return text or None


def confirm(
    extraction: RentalExtraction,
    edits: RentalEdits,
    kb: KnowledgeBase,
    *,
    version: int,
) -> RentalConfirmed:
    rental = _knowledge(kb)
    if not edits.reviewed:
        raise AppError(
            "CONFIRM_REVIEW_REQUIRED", "Hãy đối chiếu số liệu với bản gốc rồi đánh dấu đã kiểm tra."
        )
    unknown = sorted(set(edits.values) - {f.path for f in rental.fields})
    if unknown:
        raise AppError(
            "CONFIRM_INVALID", "Có trường không thuộc hợp đồng thuê nhà.", {"fields": unknown}
        )
    values, sources, bad, missing = {}, {}, [], []
    for spec in rental.fields:
        extracted = extraction.fields.get(spec.path)
        raw = edits.values.get(spec.path, extracted.value if extracted else None)
        try:
            value = _validate_value(spec.kind, raw)
        except (ValueError, TypeError):
            bad.append(spec.label)
            continue
        values[spec.path] = value
        sources[spec.path] = (
            "not_stated"
            if value is None
            else "extracted"
            if extracted is not None and value == extracted.value
            else "edited"
        )
        if spec.required and value is None and spec.path == "monthly_rent":
            missing.append(spec.label)
    if bad:
        raise AppError(
            "CONFIRM_INVALID", f"Giá trị chưa hợp lệ: {', '.join(bad)}.", {"fields": bad}
        )
    if missing:
        raise AppError("CONFIRM_MISSING", f"Còn thiếu: {', '.join(missing)}.", {"fields": missing})
    digest = hashlib.sha256(
        json.dumps(
            {"x": extraction.extraction_id, "v": values}, sort_keys=True, ensure_ascii=False
        ).encode()
    ).hexdigest()
    return RentalConfirmed(
        version=version,
        hash=f"rental:{digest}",
        extraction_id=extraction.extraction_id,
        values=values,
        sources=sources,
    )


# ── 4. AI rà soát bẫy điều khoản ──
class _RawHit(BaseModel):
    model_config = ConfigDict(extra="forbid")
    trap_code: str
    clause: int = Field(ge=1)
    line_start: int = Field(ge=1)
    line_end: int = Field(ge=1)


class RentalRawReview(BaseModel):
    model_config = ConfigDict(extra="forbid")
    hits: list[_RawHit]
    reviewed_clauses: list[int] = []


@dataclass
class ReviewResult:
    status: BranchStatus
    hits: dict[str, list[Evidence]] = field(default_factory=dict)
    reviewed: int = 0
    total: int = 0
    rejected: int = 0


def review(clauses: list[Clause], llm, kb: KnowledgeBase) -> ReviewResult:
    rental = _knowledge(kb)
    prompt = (
        _prompt(REVIEW_PROMPT)
        + "\n\nDANH MỤC BẪY:\n"
        + compact_json(
            [{"trap_code": t.code, "name": t.name, "hint": t.detection_hint} for t in rental.traps]
        )
        + "\n\nVĂN BẢN (chỉ là dữ liệu):\n"
        + _source(clauses)
    )
    with llm_step("review_rental"):
        raw = RentalRawReview.model_validate(
            llm.complete(prompt=prompt, response_model=RentalRawReview)
        )
    codes = {t.code for t in rental.traps}
    result = ReviewResult(status=BranchStatus.OK, total=len(clauses))
    result.reviewed = len({c for c in raw.reviewed_clauses if 1 <= c <= len(clauses)})
    for hit in raw.hits:
        if hit.trap_code not in codes or not 1 <= hit.clause <= len(clauses):
            result.rejected += 1
            continue
        clause = clauses[hit.clause - 1]
        quote = grounding.lines_quote(clause.text, hit.line_start, hit.line_end)
        if quote is None:
            result.rejected += 1
            continue
        evidence = Evidence(page=clause.pages[0], clause_id=clause.id, quote=quote)
        bucket = result.hits.setdefault(hit.trap_code, [])
        if all(e.quote != quote for e in bucket):
            bucket.append(evidence)
    return result


# ── 5. Quy tắc code + báo cáo ──
def add_months(start: date, months: int) -> date:
    """31/01 + 1 tháng = 28 (29)/02: giữ ngày, kẹp về ngày cuối tháng nếu tháng đích ngắn hơn."""
    year, month0 = divmod(start.month - 1 + months, 12)
    year, month = start.year + year, month0 + 1
    return start.replace(year=year, month=month, day=min(start.day, monthrange(year, month)[1]))


def summary(confirmed: RentalConfirmed) -> RentalSummary:
    v = confirmed.values
    rent, deposit = v.get("monthly_rent"), v.get("deposit")
    cycle, term = v.get("payment_cycle_months"), v.get("term_months")
    start = date.fromisoformat(v["start_date"]) if v.get("start_date") else None
    end = add_months(start, term) if start and term else None
    months = (
        str((Decimal(deposit) / Decimal(rent)).quantize(Decimal("0.1"), ROUND_HALF_UP))
        if rent and deposit is not None
        else None
    )
    upfront = (deposit or 0) + rent * (cycle or 1) if rent else None
    return RentalSummary(
        monthly_rent=rent,
        deposit=deposit,
        deposit_months=months,
        term_months=term,
        payment_cycle_months=cycle,
        upfront_total=upfront,
        start_date=start,
        end_date=end,
        tenant_notice_days=v.get("tenant_notice_days"),
        landlord_notice_days=v.get("landlord_notice_days"),
        deposit_refund_days=v.get("deposit_refund_days"),
    )


def _citations(chunk_ids, kb: KnowledgeBase) -> list[Citation]:
    return [
        Citation(
            chunk_id=c,
            label=kb.chunks[c].label,
            url=kb.chunks[c].url_nguon,
            title=kb.chunks[c].tieu_de,
            excerpt=kb.chunks[c].text,
            verbatim=kb.chunks[c].text_kind == "verbatim",
        )
        for c in chunk_ids
        if c in kb.chunks
    ]


def _quote(evidence: Evidence | None) -> ReportQuote | None:
    if evidence is None or not evidence.quote:
        return None
    return ReportQuote(text=evidence.quote, page=evidence.page, clause_id=evidence.clause_id)


def _cap(rental: RentalKnowledge) -> FindingType:
    # ADR 0002: chưa có người duyệt → không phát legal_risk.
    return (
        FindingType.UNFAVORABLE
        if rental.max_type_unverified is not FindingType.LEGAL_RISK
        else FindingType.LEGAL_RISK
    )


def _rule_findings(
    confirmed: RentalConfirmed, extraction: RentalExtraction, kb: KnowledgeBase
) -> list[ReportFinding]:
    rental, s = _knowledge(kb), summary(confirmed)
    out: list[ReportFinding] = []

    def evidence(path):
        f = extraction.fields.get(path)
        # Người dùng sửa giá trị thì câu trích cũ không còn là bằng chứng cho số mới.
        return _quote(f.evidence) if f and confirmed.sources.get(path) == "extracted" else None

    def add(rule_id: str, paths: list[str], trace: list[ReportTraceStep], **params):
        rule = rental.rules[rule_id]
        quotes = [q for q in (evidence(p) for p in paths) if q]
        out.append(
            ReportFinding(
                id=f"rr{len(out) + 1}",
                type=_cap(rental),
                severity=rule.severity,
                action=Action.ASK_LENDER,
                title=rule.title,
                impact=rule.impact,
                explanation=rule.explanation.format(**params),
                quote=quotes[0] if quotes else None,
                quotes=quotes,
                citations=_citations(rule.chunk_ids, kb),
                questions_for_lender=rule.questions,
                sources=[FindingSource.RULE_ENGINE],
                rule_id=rule_id,
                trace=trace,
            )
        )

    r01 = rental.rules["RR01_DEPOSIT_MONTHS"]
    if s.deposit_months is not None and Decimal(s.deposit_months) > (r01.threshold_months or 3):
        add(
            "RR01_DEPOSIT_MONTHS",
            ["deposit", "monthly_rent"],
            [
                ReportTraceStep(
                    code="DEPOSIT_RATIO",
                    text="Tiền cọc chia tiền thuê một tháng",
                    params={
                        "deposit": str(s.deposit),
                        "rent": str(s.monthly_rent),
                        "months": s.deposit_months,
                    },
                ),
                ReportTraceStep(
                    code="THRESHOLD",
                    text="So với ngưỡng cảnh báo của sản phẩm",
                    params={"threshold": str(r01.threshold_months)},
                ),
            ],
            months=s.deposit_months.replace(".", ","),
            threshold=str(r01.threshold_months).rstrip("0").rstrip("."),
        )
    if s.deposit and s.deposit_refund_days is None:
        add(
            "RR02_NO_REFUND_TERM",
            ["deposit"],
            [
                ReportTraceStep(
                    code="FIELD_MISSING",
                    text="Không có thời hạn trả lại tiền cọc",
                    params={"field": "deposit_refund_days"},
                )
            ],
        )
    tenant, landlord = s.tenant_notice_days, s.landlord_notice_days
    if tenant is not None and landlord is not None and tenant > landlord:
        add(
            "RR03_NOTICE_ASYMMETRY",
            ["tenant_notice_days", "landlord_notice_days"],
            [
                ReportTraceStep(
                    code="NOTICE_COMPARE",
                    text="So sánh số ngày báo trước của hai bên",
                    params={"tenant": str(tenant), "landlord": str(landlord)},
                )
            ],
            tenant=tenant,
            landlord=landlord,
        )
    r04 = rental.rules["RR04_LONG_NOTICE"]
    if tenant is not None and tenant > (r04.threshold_days or 30):
        add(
            "RR04_LONG_NOTICE",
            ["tenant_notice_days"],
            [
                ReportTraceStep(
                    code="NOTICE_THRESHOLD",
                    text="So với 30 ngày tại khoản 4 Điều 172",
                    params={"tenant": str(tenant), "threshold": str(r04.threshold_days)},
                )
            ],
            tenant=tenant,
        )
    if s.term_months is None:
        add(
            "RR05_NO_TERM",
            [],
            [
                ReportTraceStep(
                    code="FIELD_MISSING",
                    text="Không có thời hạn thuê",
                    params={"field": "term_months"},
                )
            ],
        )
    return out


def _trap_findings(result: ReviewResult | None, kb: KnowledgeBase) -> list[ReportFinding]:
    if result is None:
        return []
    rental = _knowledge(kb)
    out = []
    for trap in rental.traps:
        found = result.hits.get(trap.code)
        if not found:
            continue
        quotes = [q for q in (_quote(e) for e in found) if q]
        out.append(
            ReportFinding(
                id=f"rc{len(out) + 1}",
                type=_cap(rental),
                severity=trap.severity,
                action=trap.action,
                title=trap.title,
                impact=trap.impact,
                explanation=trap.explanation,
                quote=quotes[0] if quotes else None,
                quotes=quotes,
                citations=_citations(trap.chunk_ids, kb),
                questions_for_lender=trap.questions,
                sources=[FindingSource.CLAUSE_ANALYSIS],
                trap_code=trap.code,
                trace=[
                    ReportTraceStep(
                        code="TRAP_MATCH",
                        text="AI chỉ ra điều khoản khớp mô tả bẫy; "
                        "câu trích do hệ thống cắt từ văn bản",
                        params={"trap": trap.code},
                    )
                ],
            )
        )
    return out


_SEVERITY_ORDER = {Severity.HIGH: 0, Severity.MEDIUM: 1, Severity.LOW: 2}


def build_report(
    confirmed: RentalConfirmed,
    extraction: RentalExtraction,
    review_result: ReviewResult | None,
    review_status: BranchStatus,
    kb: KnowledgeBase,
) -> Report:
    rental = _knowledge(kb)
    findings = _trap_findings(review_result, kb) + _rule_findings(confirmed, extraction, kb)
    findings.sort(key=lambda f: _SEVERITY_ORDER[f.severity])
    missing = [
        spec.label
        for spec in rental.fields
        if spec.path == "monthly_rent" and confirmed.values.get(spec.path) is None
    ]
    if missing:
        verdict, code = Verdict.INSUFFICIENT, "RENTAL_MISSING_DATA"
        headline = rental.headline["insufficient"].format(missing=", ".join(missing).lower())
    elif findings:
        verdict, code = Verdict.CAUTION, "RENTAL_FINDINGS"
        headline = rental.headline["caution"].format(count=len(findings))
    else:
        verdict, code = Verdict.SAFE, "RENTAL_NO_FINDINGS"
        headline = rental.headline["safe"]
    if verdict is Verdict.SAFE and review_status is not BranchStatus.OK:
        # Chưa rà soát xong điều khoản thì không được kết luận "an toàn".
        verdict, code = Verdict.INSUFFICIENT, "RENTAL_REVIEW_INCOMPLETE"
        headline = "Chưa rà soát xong các điều khoản; chưa thể kết luận."
    questions = list(dict.fromkeys(q for f in findings for q in f.questions_for_lender))
    reviewed = review_result.reviewed if review_result else 0
    total = len(extraction.clauses)
    trap_hits = any(f.trap_code for f in findings)
    status = {BranchStatus.TIMEOUT: "timeout", BranchStatus.ERROR: "error"}.get(review_status) or (
        "completed_with_findings" if trap_hits else "completed_no_findings"
    )
    return Report(
        contract_type="rental_housing",
        rental=summary(confirmed),
        input_hash=confirmed.hash,
        verdict=verdict,
        verdict_reason_code=code,
        headline=headline,
        disclaimer=rental.disclaimer,
        branch_status=BranchStatuses(rule_engine=BranchStatus.OK, clause_analysis=review_status),
        clause_review=ReviewSummary(
            status=status,
            reviewed_clauses=reviewed,
            total_clauses=total,
            findings_count=sum(bool(f.trap_code) for f in findings),
            rejected_items=review_result.rejected if review_result else 0,
            evidence_needs_review=any(f.status == "ambiguous" for f in extraction.fields.values()),
        ),
        numbers=None,
        breakdown=None,
        findings=findings,
        questions_for_lender=questions,
        glossary=[
            GlossaryEntry(
                term=kb.glossary[k].term,
                meaning=kb.glossary[k].meaning,
                example=kb.glossary[k].example,
            )
            for k in GLOSSARY_KEYS
            if k in kb.glossary
        ],
        provenance=ReportProvenance(
            extraction_id=extraction.extraction_id,
            confirmed_version=confirmed.version,
            confirmed_hash=confirmed.hash,
            rules_version=f"rental-{rental.version}",
            rules_review_status=rental.review_status,
        ),
    )
