"""Cửa vào duy nhất của module `output_guard` (người làm: Lộc).

Chữ ký so với Phan_cong §3.2: thêm `aggregated` (Report là view model gộp loại finding,
kết luận, trạng thái nhánh, ADR 0003) và cho `calc`/`confirmed` là `None` ở ca out_of_scope.

Kiểm tra: số trong lời văn, trích dẫn ∈ kho, cụm từ cấm, disclaimer + gợi ý tư vấn viên.
Lỗi → thay đoạn đó bằng template an toàn và ghi log; không chặn cả báo cáo.
"""

import logging

from app.contracts.calc import CalculationResult
from app.contracts.enums import Verdict
from app.contracts.finding import Finding, TraceStep
from app.contracts.loan import ConfirmedLoanInfo
from app.contracts.report import (
    AggregatedResult,
    Citation,
    Report,
    ReportBreakdown,
    ReportCashFlow,
    ReportCostItem,
    ReportDraft,
    ReportFinding,
    ReportNumbers,
    ReportProvenance,
    ReportQuote,
    ReportTraceStep,
)
from app.platform.knowledge.models import KnowledgeBase

from .numbers import allowed_numbers, unknown_numbers
from .observations import present

log = logging.getLogger(__name__)


class _Checker:
    def __init__(self, allowed, kb: KnowledgeBase):
        self.allowed = allowed
        self.forbidden = [p.casefold() for p in kb.guard.forbidden_phrases]
        self.replaced: list[str] = []

    def ok(self, text: str | None, where: str) -> bool:
        if text is None:
            return True
        bad = unknown_numbers(text, self.allowed)
        hit = [p for p in self.forbidden if p in text.casefold()]
        if bad or hit:
            self.replaced.append(where)
            log.warning("output_guard: thay %s (số lạ=%s, cụm cấm=%s)", where, bad, hit)
            return False
        return True


def _citations(items: list[Citation], kb: KnowledgeBase) -> list[Citation]:
    """Chỉ giữ chunk_id có trong kho; nhãn và URL dựng lại từ kho (không tin bản nháp)."""
    out = []
    for c in items:
        chunk = kb.chunks.get(c.chunk_id)
        if chunk is None:
            log.warning("output_guard: bỏ trích dẫn ngoài kho %s", c.chunk_id)
            continue
        out.append(
            Citation(
                chunk_id=c.chunk_id,
                label=chunk.label,
                url=chunk.url_nguon,
                title=chunk.tieu_de,
                excerpt=chunk.text,
                verbatim=chunk.text_kind == "verbatim",
            )
        )
    return out


def _quotes(finding: Finding) -> list[ReportQuote]:
    """Mọi vị trí có câu trích, không trùng: điều kiện có thể nằm ở trang/điều khác."""
    out: list[ReportQuote] = []
    for loc in finding.locations:
        if not loc.quote:
            continue
        quote = ReportQuote(
            text=loc.quote, page=loc.page, clause_id=loc.clause_id, highlights=[loc.quote]
        )
        if quote not in out:
            out.append(quote)
    return out


def _trace_text(step: TraceStep, kb: KnowledgeBase) -> str | None:
    templates = kb.templates.report.trace_steps
    params = step.params
    if step.code == "RULE_TRIGGERED":
        key = (
            "RULE_TRIGGERED"
            if params.get("rule_verified") == "true"
            else "RULE_TRIGGERED_UNVERIFIED"
        )
        return templates[key].format(rule_id=params.get("rule_id", ""))
    if step.code == "LLM_CLAUSE_MATCH":
        trap = kb.traps.get(params.get("trap_code", ""))
        return templates[step.code].format(trap_name=trap.name if trap else "")
    if step.code == "TYPE_LIMITED":
        return templates.get(f"TYPE_LIMITED_{params.get('reason')}")
    if step.code == "DOWNGRADED":
        labels = kb.templates.report.validation_errors
        errors = [labels.get(e, e) for e in params.get("errors", "").split(",") if e]
        return templates[step.code].format(errors="; ".join(errors))
    return templates.get(step.code)


def _trace(finding: Finding, kb: KnowledgeBase) -> list[ReportTraceStep]:
    """Dựng câu từ template cố định; bước không có template thì bỏ và ghi log (không đoán)."""
    out = []
    for step in finding.trace:
        text = _trace_text(step, kb)
        if text is None:
            log.warning("output_guard: thiếu template trace %s", step.code)
            continue
        out.append(ReportTraceStep(code=step.code, text=text, params=step.params))
    return out


def _provenance(confirmed: ConfirmedLoanInfo | None, kb: KnowledgeBase) -> ReportProvenance:
    return ReportProvenance(
        extraction_id=confirmed.extraction_id if confirmed else None,
        confirmed_version=confirmed.version if confirmed else None,
        confirmed_hash=confirmed.hash if confirmed else None,
        classification_hash=confirmed.classification_hash if confirmed else None,
        rules_version=kb.rules.version,
        rules_review_status=kb.rules.review_status,
    )


def _breakdown(calc, confirmed, kb: KnowledgeBase) -> ReportBreakdown | None:
    if calc is None or not calc.cashflows:
        return None
    labels = kb.templates.report
    money = {f"money_items[{m.id}]": m.label for m in confirmed.money_items} if confirmed else {}
    flows = []
    for flow in calc.cashflows:
        if flow.kind == "repayment":
            n = int(flow.ref.rsplit("[", 1)[1].rstrip("]")) + 1
            label = labels.cashflow_labels["repayment"].format(n=n)
        elif flow.kind == "fee":
            label = labels.cashflow_labels["fee"].format(label=money.get(flow.ref, flow.ref))
        else:
            label = labels.cashflow_labels["disbursement"]
        flows.append(
            ReportCashFlow(date=flow.date, label=label, amount=flow.amount, kind=flow.kind)
        )

    def rows(items):
        return [
            ReportCostItem(
                label=labels.cost_labels.get(item.ref) or money.get(item.ref, item.ref),
                amount_total=item.amount_total,
                reason=labels.cost_reasons[item.reason_code],
            )
            for item in items
        ]

    return ReportBreakdown(
        cashflows=flows,
        cost_items=rows(calc.cost_items),
        excluded_items=rows(calc.excluded_items),
    )


def show_multiple(cap_multiple, kb: KnowledgeBase) -> bool:
    """Design.md D15: so trên Decimal; không có bội số thì luôn hiện thanh so sánh."""
    return cap_multiple is not None and cap_multiple >= kb.display.show_multiple_min


def run(
    draft: ReportDraft,
    aggregated: AggregatedResult,
    calc: CalculationResult | None,
    confirmed: ConfirmedLoanInfo | None,
    kb: KnowledgeBase,
) -> Report:
    checker = _Checker(allowed_numbers(aggregated, calc, confirmed, kb), kb)
    verdicts = kb.templates.verdicts
    fallback = kb.templates.findings["GUARD_FALLBACK"]

    headline = draft.headline
    if not checker.ok(headline, "headline"):
        headline = verdicts.fallback_headlines[aggregated.verdict.value]

    drafts = {d.finding_id: d for d in draft.findings}
    findings, questions = [], []
    for finding in aggregated.findings:
        d = drafts.get(finding.id)
        if d is None:
            log.warning("output_guard: finding %s không có bản nháp", finding.id)
            title, impact, explanation, calc_text, qs, cites = (
                fallback.title,
                fallback.impact,
                fallback.explanation,
                None,
                [],
                [],
            )
        else:
            title = d.title if checker.ok(d.title, f"{finding.id}.title") else fallback.title
            impact = d.impact if checker.ok(d.impact, f"{finding.id}.impact") else fallback.impact
            explanation = (
                d.explanation
                if checker.ok(d.explanation, f"{finding.id}.explanation")
                else fallback.explanation
            )
            calc_text = d.calc_text if checker.ok(d.calc_text, f"{finding.id}.calc") else None
            qs = [
                q
                for i, q in enumerate(d.questions_for_lender)
                if checker.ok(q, f"{finding.id}.q{i}")
            ]
            cites = _citations(d.citations, kb)
        quotes = _quotes(finding)
        findings.append(
            ReportFinding(
                id=finding.id,
                type=finding.type,
                severity=finding.severity,
                action=finding.action,
                title=title,
                impact=impact,
                explanation=explanation,
                quote=quotes[0] if quotes else None,
                quotes=quotes,
                calc_text=calc_text,
                citations=cites,
                questions_for_lender=qs,
                sources=finding.sources,
                rule_id=finding.rule_id,
                trap_code=finding.trap_code,
                original_type=finding.original_type,
                validation_errors=finding.validation_errors,
                trace=_trace(finding, kb),
            )
        )
        questions += qs

    disclaimer = draft.disclaimer.strip() or verdicts.disclaimer
    if aggregated.verdict in (Verdict.HIGH_RISK, Verdict.INSUFFICIENT) and (
        verdicts.advisor_hint not in disclaimer
    ):
        disclaimer = f"{disclaimer} {verdicts.advisor_hint}"

    numbers = None
    if calc is not None and confirmed is not None and confirmed.amount_received.value is not None:
        numbers = ReportNumbers(
            amount_received=confirmed.amount_received.value,
            total_paid=calc.total_paid,
            term=confirmed.term.value,
            legal_rate=calc.legal_rate.value,
            rate_zone=calc.rate_zone,
            cap_multiple=calc.cap_multiple,
            show_multiple=show_multiple(calc.cap_multiple, kb),
        )
    return Report(
        input_hash=confirmed.hash if confirmed is not None else aggregated.input_hash,
        verdict=aggregated.verdict,
        verdict_reason_code=aggregated.verdict_reason_code,
        headline=headline,
        disclaimer=disclaimer,
        branch_status=aggregated.branch_status,
        clause_review=aggregated.clause_review,
        observations=[
            note for o in aggregated.observations if (note := present(o, kb)) is not None
        ],
        numbers=numbers,
        breakdown=_breakdown(calc, confirmed, kb),
        findings=findings,
        questions_for_lender=list(dict.fromkeys(questions)),
        glossary=draft.glossary,
        provenance=_provenance(confirmed, kb),
    )
