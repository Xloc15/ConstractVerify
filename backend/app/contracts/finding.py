"""Finding dùng chung cho rule_engine, clause_analysis, aggregate (Data_Contracts §9.1).

Finding KHÔNG chứa câu giải thích: câu chữ do `explain` sinh vào ReportDraft.
"""

from typing import Annotated, Any

from pydantic import Field, model_validator

from app.contracts.base import ContractModel
from app.contracts.common import Confidence, Evidence
from app.contracts.enums import (
    Action,
    FindingSource,
    FindingType,
    Severity,
    ValidationErrorCode,
)


class TraceStep(ContractModel):
    """Một bước của quá trình đánh giá, do code ghi ngay khi quyết định (XAI, A3).

    Không phải lời giải thích do LLM kể lại. `params` chỉ chứa giá trị code đã có (mã, số dạng
    chuỗi); câu chữ hiển thị do output_guard dựng từ template.
    """

    code: str
    """RULE_TRIGGERED | TYPE_LIMITED | LLM_CLAUSE_MATCH | DOWNGRADED | MERGED"""
    params: dict[str, str] = {}


class FindingConfidence(ContractModel):
    extraction: Confidence | None = None
    finding: Confidence | None = None


class Finding(ContractModel):
    id: Annotated[str, Field(pattern=r"^f[rc]\d+$")]
    """`fr1`… (rule_engine) · `fc1`… (clause_analysis)."""
    sources: Annotated[list[FindingSource], Field(min_length=1)]
    """Có cả hai nguồn khi đã gộp trùng."""
    type: FindingType
    original_type: FindingType | None = None
    """Chỉ có khi bị hạ xuống insufficient_basis."""
    severity: Severity
    trap_code: Annotated[str, Field(pattern=r"^T\d{2}$")] | None = None
    rule_id: str | None = None
    locations: list[Evidence] = []
    calc_refs: list[str] = []
    """Các trường của CalculationResult được dùng."""
    legal_basis: list[str] = []
    """chunk_id trong kho luật."""
    confidence: FindingConfidence = FindingConfidence()
    action: Action
    validation_errors: list[ValidationErrorCode] = []
    params: dict[str, Any] = {}
    """Tham số do CODE tính để điền câu template ở `explain` (số tiền, tỷ lệ, `variant`…).
    Không chứa câu chữ. Quy ước hậu tố khóa: `*_vnd` tiền, `*_rate` tỷ lệ, `*_x` bội số."""
    trace: list[TraceStep] = []
    """Các bước đã dẫn tới finding này, theo thứ tự thời gian."""

    @model_validator(mode="after")
    def _check(self) -> "Finding":
        if self.trap_code is None and self.rule_id is None:
            raise ValueError("Finding cần ít nhất một trong trap_code, rule_id")
        if self.original_type is not None and self.type is not FindingType.INSUFFICIENT_BASIS:
            raise ValueError("original_type chỉ có khi type=insufficient_basis")
        return self


class ClauseFindingRaw(ContractModel):
    """Đầu ra thô của LLM #2; clause_analysis chuyển sang Finding (§9.1)."""

    clause_id: str
    trap_code: str
    type: FindingType
    """Không được vượt max_type của mã bẫy (kiểm ở clause_analysis và aggregate)."""
    quote: str
    legal_chunk_ids: list[str] = Field(default_factory=list)
    """Chỉ được chọn trong danh sách đoạn luật đã đưa vào prompt.

    Dùng default_factory để JSON schema không có `default` (strict structured output không nhận).
    """
    short_reason: str
    """Chỉ để debug, không hiển thị."""
    confidence: Confidence
