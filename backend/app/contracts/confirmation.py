"""Additive HTTP view for explicit intake review; amounts remain code-owned."""

from typing import Any

from app.contracts.base import ContractModel
from app.contracts.explanation import FieldExplanation


class ReviewItem(ContractModel):
    path: str
    value: Any = None
    status: str = "found"
    data_state: str | None = None
    source: str = "extracted"
    page: int | None = None
    quote: str | None = None
    confidence: float | None = None
    confirmed: bool = False
    explanation: FieldExplanation | None = None


class ConfirmView(ContractModel):
    extraction_id: str
    based_on_version: int | None = None
    pending_count: int
    pending: list[str]
    fields: list[ReviewItem]
    derived: dict[str, Any] | None = None
    additional_explanations: list[FieldExplanation] = []
    classification_hash: str | None = None
    scope_explanations: list[str] = []
    issues: list[dict[str, Any]] = []
    warning: str | None = None
    scope: str | None = None
    confidence_threshold: float = 0.8  # provisional display threshold, not a correctness score
