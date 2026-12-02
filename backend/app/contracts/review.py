"""Additive review evidence; observations are not legal findings or cashflows."""

from typing import Literal

from pydantic import Field

from app.contracts.base import ContractModel
from app.contracts.common import Evidence
from app.contracts.finding import Finding
from app.contracts.reading import PageReadSummary

ObservationKind = Literal[
    "template_blank",
    "unselected_option",
    "repayment_rule",
    "prepayment_rule",
    "conditional_cost",
    "unclear_party",
    "reference_check",
    "recall_condition",
    "missing_term",
]


class ReviewSource(ContractModel):
    label: str
    url: str
    summary: str
    applicability: str
    retrieved_at: str | None = None
    source_sha256: str | None = None
    articles: list[str] = Field(default_factory=list)
    retrieval_status: str = "not_recorded"
    review_status: Literal["approve_pending_human"] = "approve_pending_human"


class ReviewObservation(ContractModel):
    kind: ObservationKind
    evidence: list[Evidence] = Field(min_length=1)
    applicability: list[Evidence] = Field(default_factory=list)
    """Original conditional/alternative branch text, not an invented condition."""
    subject: str | None = None
    owner: str | None = None
    group: str | None = None
    block: str | None = None
    detail_code: str | None = None
    params: dict[str, str] = Field(default_factory=dict)
    """Code-extracted literal values, not arbitrary LLM explanation or arithmetic."""


class ObservationReference(Evidence):
    line_start: int | None = Field(default=None, ge=1)
    line_end: int | None = Field(default=None, ge=1)


class RawReviewObservation(ContractModel):
    kind: ObservationKind
    evidence: list[ObservationReference] = Field(min_length=1)
    applicability: list[ObservationReference] = Field(default_factory=list)


class ClauseReviewResult(ContractModel):
    findings: list[Finding] = Field(default_factory=list)
    observations: list[ReviewObservation] = Field(default_factory=list)
    reviewed_clause_ids: list[str] = Field(default_factory=list)
    total_clauses: int = 0
    invalid_items: int = 0
    partial: bool = True
    sent_clause_ids: list[str] = Field(default_factory=list)


class ReviewSummary(ContractModel):
    status: Literal[
        "pending",
        "completed_with_findings",
        "completed_no_findings",
        "partial",
        "error",
        "timeout",
        "skipped",
    ] = "pending"
    reviewed_clauses: int = 0
    total_clauses: int = 0
    findings_count: int = 0
    observations_count: int = 0
    rejected_items: int = 0
    scope_needs_verification: bool = False
    evidence_needs_review: bool = False
    pages_read: list[int] = Field(default_factory=list)
    pages_sent: list[int] = Field(default_factory=list)
    pages_reviewed: list[int] = Field(default_factory=list)
    source_pages: list[PageReadSummary] = Field(default_factory=list)
    """Counts/method/quality only; raw text stays in the extraction snapshot."""


class ReportObservation(ContractModel):
    kind: ObservationKind
    subject: str | None = None
    owner: str | None = None
    group: str | None = None
    block: str | None = None
    impact: str | None = None
    questions: list[str] = Field(default_factory=list)
    legal_context: list[ReviewSource] = Field(default_factory=list)
    explanation: str
    evidence: list[Evidence] = Field(default_factory=list)
    applicability: list[Evidence] = Field(default_factory=list)
