"""Cửa vào duy nhất của module `explain` (người làm: Lộc).

Chữ ký hàm: docs/ConstractVerify_Phan_cong.md §3.2, `calc` được `None` cho ca out_of_scope.
Mặc định dùng template. LLM #3 (tùy chọn) chỉ viết lại `headline` từ danh sách sự kiện
được phép; output_guard kiểm số và thay bằng template nếu sai. Trích dẫn do CODE dựng.
"""

import json
import logging
import re

from pydantic import BaseModel, ConfigDict

from app.contracts.calc import CalculationResult
from app.contracts.report import (
    AggregatedResult,
    Citation,
    DraftFinding,
    GlossaryEntry,
    ReportDraft,
)
from app.platform.knowledge.models import KnowledgeBase
from app.platform.llm.client import LLMClient

from .formatting import render_params

log = logging.getLogger(__name__)


class HeadlineOutput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    headline: str


def citations(chunk_ids: list[str], kb: KnowledgeBase) -> list[Citation]:
    return [
        Citation(
            chunk_id=c,
            label=kb.chunks[c].label,
            url=kb.chunks[c].url_nguon,
            title=kb.chunks[c].tieu_de,
            excerpt=kb.chunks[c].text,
            verbatim=kb.chunks[c].text_kind == "verbatim",
        )
        for c in dict.fromkeys(chunk_ids)
        if c in kb.chunks
    ]


def headline(aggregated: AggregatedResult, kb: KnowledgeBase) -> str:
    labels = kb.templates.report.field_labels
    template = kb.templates.verdicts.headlines[aggregated.verdict_reason_code]
    return template.format(**render_params(aggregated.verdict_reason_params, labels))


def _assumption_questions(finding, calc: CalculationResult | None, kb: KnowledgeBase):
    if calc is None:
        return []
    labels = kb.templates.report.field_labels
    out = []
    for code in finding.params.get("depends_on", []):
        template = kb.templates.assumptions[code]
        for assumption in calc.assumptions:
            if assumption.code == code and template.question:
                out.append(
                    template.question.format(**render_params(assumption.detail_params, labels))
                )
    return out


def draft_finding(finding, calc, kb: KnowledgeBase) -> tuple[DraftFinding, list[str]]:
    variant = finding.params.get("variant")
    template = kb.finding_template(
        f"{finding.rule_id}.{variant}" if finding.rule_id and variant else None,
        finding.rule_id,
        finding.trap_code,
    )
    values = render_params(finding.params, kb.templates.report.field_labels)
    questions = [q.format(**values) for q in template.questions]
    questions += _assumption_questions(finding, calc, kb)
    return (
        DraftFinding(
            finding_id=finding.id,
            title=template.title.format(**values),
            explanation=template.explanation.format(**values),
            impact=template.impact.format(**values),
            questions_for_lender=list(dict.fromkeys(questions)),
            action=finding.action,
            citations=citations(finding.legal_basis, kb),
            calc_text=template.calc.format(**values) if template.calc else None,
        ),
        template.glossary,
    )


def _llm_headline(llm: LLMClient, aggregated: AggregatedResult, base: str) -> str:
    facts = {
        "verdict": aggregated.verdict,
        "headline_template": base,
        "params": aggregated.verdict_reason_params,
    }
    prompt = (
        "Viết lại câu kết luận sau cho tự nhiên, dễ hiểu, tối đa 30 từ, tiếng Việt. "
        "Chỉ dùng đúng các con số có trong headline_template. Không thêm sự kiện, không kết "
        "luận phạm tội, không khuyên kiện.\n" + json.dumps(facts, ensure_ascii=False, default=str)
    )
    try:
        proposed = llm.complete(prompt=prompt, images=[], response_model=HeadlineOutput).headline
        # Numeric allowlists cannot prove semantic equivalence; only presentation changes pass.
        if re.findall(r"\w+", proposed.casefold()) == re.findall(r"\w+", base.casefold()):
            return proposed
        return base
    except Exception:  # LLM #3 là tùy chọn: lỗi thì giữ template, không chặn báo cáo
        log.warning("explain: LLM #3 lỗi, dùng template")
        return base


def run(
    aggregated: AggregatedResult,
    calc: CalculationResult | None,
    kb: KnowledgeBase,
    llm: LLMClient | None,
) -> ReportDraft:
    base = headline(aggregated, kb)
    findings, glossary_keys = [], []
    for finding in aggregated.findings:
        draft, keys = draft_finding(finding, calc, kb)
        findings.append(draft)
        glossary_keys += keys
    if calc is not None and calc.legal_rate.value is not None:
        glossary_keys.insert(0, "legal_rate")
    glossary = [
        GlossaryEntry(
            term=kb.glossary[k].term, meaning=kb.glossary[k].meaning, example=kb.glossary[k].example
        )
        for k in dict.fromkeys(glossary_keys)
        if k in kb.glossary
    ]
    return ReportDraft(
        headline=_llm_headline(llm, aggregated, base) if llm is not None else base,
        findings=findings,
        glossary=glossary,
        disclaimer=kb.templates.verdicts.disclaimer,
    )
