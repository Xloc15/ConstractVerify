"""Cửa vào duy nhất của module `clause_analysis` (người làm: Lộc).

Chữ ký hàm: docs/ConstractVerify_Phan_cong.md §3.2. LLM #2 + RAG lọc metadata.
LLM chỉ đọc và phân loại; mọi kiểm chứng cuối cùng nằm ở `aggregate`.
"""

import hashlib
import json
import logging
import threading
import time
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from app.contracts.classification import Classification
from app.contracts.common import Evidence
from app.contracts.errors import AppError
from app.contracts.extraction import Clause
from app.contracts.finding import ClauseFindingRaw, Finding, TraceStep
from app.contracts.review import ClauseReviewResult, RawReviewObservation
from app.platform.knowledge.models import KnowledgeBase
from app.platform.llm.client import LLMClient
from app.platform.llm.feedback import validation_feedback
from app.platform.llm.prompting import compact_json

from .retriever import chunks_for, traps_for
from .review import validate_observations
from .source_notes import merge_notes

PROMPT_VERSION = "clause_analysis.v2"
log = logging.getLogger(__name__)
RANK = {"insufficient_basis": 0, "unfavorable": 1, "legal_risk": 2, "fraud_signal": 3}

_cache: dict[str, ClauseReviewResult] = {}
_cache_lock = threading.Lock()
_cache_times: dict[str, float] = {}
CACHE_TTL_S = 300
CACHE_MAX_ITEMS = 64


class ClauseAnalysisOutput(BaseModel):
    """Schema structured output của LLM #2."""

    model_config = ConfigDict(extra="forbid")
    findings: list[ClauseFindingRaw]
    observations: list[RawReviewObservation] = Field(default_factory=list)
    reviewed_clause_ids: list[str] = Field(default_factory=list)


def cache_key(clauses: list[Clause], classification: Classification, model: str = "") -> str:
    """hash(clauses + rule_set + lender_kind) (Kien_truc §2 mục 4b), thêm prompt và model."""
    payload = json.dumps(
        {
            "prompt": PROMPT_VERSION,
            "prompt_content": (
                Path(__file__).parent / "prompts" / f"{PROMPT_VERSION}.md"
            ).read_text(encoding="utf-8"),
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
        "ĐIỀU KHOẢN": [
            {
                "clause_id": c.id,
                "pages": c.pages,
                "heading": c.heading,
                "lines": [
                    {"line": n, "text": line} for n, line in enumerate(c.text.splitlines(), 1)
                ],
            }
            for c in clauses
        ],
    }
    body = "\n\n".join(f"## {name}\n{compact_json(items)}" for name, items in sections.items())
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
        trace = [
            TraceStep(
                code="LLM_CLAUSE_MATCH",
                params={
                    "trap_code": trap.code,
                    "clause_id": raw.clause_id,
                    "llm_type": kind,
                    "prompt_version": PROMPT_VERSION,
                },
            )
        ]
        if RANK[kind] > RANK[trap.max_type.value]:
            trace.append(
                TraceStep(
                    code="TYPE_LIMITED",
                    params={
                        "wanted": kind,
                        "applied": trap.max_type.value,
                        "reason": "trap_max_type",
                    },
                )
            )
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
                trace=trace,
            )
        )
    return findings


def run_detailed(
    clauses: list[Clause],
    classification: Classification,
    llm: LLMClient,
    kb: KnowledgeBase,
    *,
    use_cache: bool = False,
) -> ClauseReviewResult:
    if classification.rule_set is None or not clauses:
        return ClauseReviewResult(total_clauses=len(clauses))
    knowledge_hash = hashlib.sha256(
        json.dumps(
            {
                "traps": [t.model_dump(mode="json") for t in kb.traps.values()],
                "chunks": [c.model_dump(mode="json") for c in kb.chunks.values()],
            },
            sort_keys=True,
        ).encode()
    ).hexdigest()
    key = cache_key(clauses, classification, getattr(llm, "model", "")) + knowledge_hash
    with _cache_lock:
        now = time.monotonic()
        for stale in list(_cache):
            if now - _cache_times.get(stale, 0) >= CACHE_TTL_S:
                _cache.pop(stale, None)
                _cache_times.pop(stale, None)
        if use_cache and key in _cache:
            return _cache[key].model_copy(deep=True)
    traps = traps_for(classification, kb)
    chunks = chunks_for(classification, traps, kb)
    prompt = build_prompt(clauses, traps, chunks)
    if len(prompt) > 180_000:
        raise AppError(
            "CLAUSE_INPUT_LIMIT", "Nội dung vượt giới hạn một lượt rà soát; chưa gửi phân tích."
        )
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
    observations, invalid = validate_observations(output.observations, clauses)
    expected = {c.id for c in clauses}
    supplied = set(output.reviewed_clause_ids)
    invalid += len(output.findings) - len(findings) + len(supplied - expected)
    supplied_chunks = {c.chunk_id for c in chunks}
    invalid += sum(
        any(cid not in supplied_chunks for cid in f.legal_chunk_ids) for f in output.findings
    )
    result = ClauseReviewResult(
        findings=findings,
        observations=merge_notes(observations, clauses),
        sent_clause_ids=[c.id for c in clauses],
        reviewed_clause_ids=sorted(supplied & expected),
        total_clauses=len(clauses),
        invalid_items=invalid,
        partial=bool(invalid or supplied != expected),
    )
    if use_cache:
        with _cache_lock:
            while len(_cache) >= CACHE_MAX_ITEMS:
                oldest = next(iter(_cache))
                _cache.pop(oldest)
                _cache_times.pop(oldest, None)
            _cache[key] = result.model_copy(deep=True)
            _cache_times[key] = time.monotonic()
    return result


def run(clauses, classification, llm, kb) -> list[Finding]:
    """Compatibility entry point for existing callers/fixtures."""
    return run_detailed(clauses, classification, llm, kb, use_cache=True).findings
