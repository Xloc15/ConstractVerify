"""Cửa vào duy nhất của module `clause_analysis` (người làm: Lộc).

Chữ ký hàm: docs/ConstractVerify_Phan_cong.md §3.2. LLM #2 + RAG lọc metadata.
LLM chỉ đọc và phân loại; mọi kiểm chứng cuối cùng nằm ở `aggregate`.
"""

import hashlib
import json
import logging
import threading
from pathlib import Path

from pydantic import BaseModel, ConfigDict, ValidationError

from app.contracts.classification import Classification
from app.contracts.common import Evidence
from app.contracts.errors import AppError
from app.contracts.extraction import Clause
from app.contracts.finding import ClauseFindingRaw, Finding
from app.platform.knowledge.models import KnowledgeBase
from app.platform.llm.client import LLMClient
from app.platform.llm.feedback import validation_feedback

from .retriever import chunks_for, traps_for

PROMPT_VERSION = "clause_analysis.v1"
log = logging.getLogger(__name__)
RANK = {"insufficient_basis": 0, "unfavorable": 1, "legal_risk": 2, "fraud_signal": 3}

_cache: dict[str, list[Finding]] = {}
_cache_lock = threading.Lock()


class ClauseAnalysisOutput(BaseModel):
    """Schema structured output của LLM #2."""

    model_config = ConfigDict(extra="forbid")
    findings: list[ClauseFindingRaw]


def cache_key(clauses: list[Clause], classification: Classification, model: str = "") -> str:
    """hash(clauses + rule_set + lender_kind) (Kien_truc §2 mục 4b), thêm prompt và model."""
    payload = json.dumps(
        {
            "prompt": PROMPT_VERSION,
            "model": model,
            "clauses": [c.model_dump(mode="json") for c in clauses],
            "rule_set": classification.rule_set,
            "lender_kind": classification.lender_kind,
        },
        sort_keys=True,
        ensure_ascii=False,
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def build_prompt(clauses, traps, chunks) -> str:
    head = (Path(__file__).parent / "prompts" / f"{PROMPT_VERSION}.md").read_text(encoding="utf-8")
    sections = {
        "DANH MỤC BẪY": [
            {
                "trap_code": t.code,
                "name": t.name,
                "description": t.description,
                "detection_hint": t.detection_hint,
                "max_type": t.max_type.value,
            }
            for t in traps
        ],
        "ĐOẠN LUẬT": [{"chunk_id": c.chunk_id, "label": c.label, "text": c.text} for c in chunks],
        "ĐIỀU KHOẢN": [{"clause_id": c.id, "heading": c.heading, "text": c.text} for c in clauses],
    }
    body = "\n\n".join(
        f"## {name}\n{json.dumps(items, ensure_ascii=False, indent=1)}"
        for name, items in sections.items()
    )
    return f"{head}\n\n{body}"


def _convert(raw_items, clauses, traps, chunk_ids) -> list[Finding]:
    by_clause = {c.id: c for c in clauses}
    by_trap = {t.code: t for t in traps}
    findings: list[Finding] = []
    for raw in raw_items:
        trap = by_trap.get(raw.trap_code)
        if trap is None:
            # Mã ngoài danh mục đã cấp: không thể là Finding hợp lệ (pattern T\d\d) → bỏ, ghi log.
            log.warning("clause_analysis: bỏ trap_code ngoài danh mục %s", raw.trap_code)
            continue
        kind = raw.type.value
        if RANK[kind] > RANK[trap.max_type.value]:
            kind = trap.max_type.value  # không vượt max_type (§9.1)
        clause = by_clause.get(raw.clause_id)
        page = clause.pages[0] if clause else 1
        findings.append(
            Finding(
                id=f"fc{len(findings) + 1}",
                sources=["clause_analysis"],
                type=kind,
                severity=trap.severity,
                trap_code=trap.code,
                rule_id=trap.rule_id,
                locations=[Evidence(page=page, clause_id=raw.clause_id, quote=raw.quote)],
                # Chỉ giữ chunk_id nằm trong danh sách đã đưa vào prompt.
                legal_basis=[c for c in raw.legal_chunk_ids if c in chunk_ids],
                confidence={"finding": raw.confidence},
                action=trap.action,
            )
        )
    return findings


def run(
    clauses: list[Clause], classification: Classification, llm: LLMClient, kb: KnowledgeBase
) -> list[Finding]:
    if classification.rule_set is None or not clauses:
        return []
    key = cache_key(clauses, classification, getattr(llm, "model", ""))
    with _cache_lock:
        if key in _cache:
            return [f.model_copy(deep=True) for f in _cache[key]]
    traps = traps_for(classification, kb)
    chunks = chunks_for(classification, traps, kb)
    prompt = build_prompt(clauses, traps, chunks)
    feedback = None
    for attempt in range(2):
        try:
            output = llm.complete(
                prompt=prompt, images=[], response_model=ClauseAnalysisOutput, feedback=feedback
            )
            output = ClauseAnalysisOutput.model_validate(
                output.model_dump() if isinstance(output, BaseModel) else output
            )
            break
        except ValidationError as exc:
            if attempt:
                raise AppError(
                    "CLAUSE_ANALYSIS_SCHEMA_INVALID",
                    "Chưa phân tích được điều khoản. Vui lòng thử lại.",
                ) from None
            feedback = validation_feedback(exc, "Chỉ dùng trap_code, clause_id, chunk_id đã cấp.")
    findings = _convert(output.findings, clauses, traps, {c.chunk_id for c in chunks})
    with _cache_lock:
        _cache[key] = [f.model_copy(deep=True) for f in findings]
    return findings
