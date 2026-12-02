"""Source-only structure handed to downstream modules; never executable loan terms."""

from typing import Literal

from pydantic import Field

from app.contracts.base import ContractModel
from app.contracts.common import Evidence


class SourceUnit(ContractModel):
    evidence: Evidence
    line_start: int = Field(ge=1)
    line_end: int = Field(ge=1)
    article: str | None = None
    provision: str | None = None
    owner: Literal["lender", "borrower"] | None = None
    party_label: str | None = None
    kind: Literal["content", "party", "option", "header_footer"] = "content"
    selection: Literal["selected", "not_applicable", "unresolved"] | None = None
    references: list[str] = Field(default_factory=list)


class SourceFact(ContractModel):
    field: str
    evidence: Evidence
    state: Literal["partial", "not_applicable", "needs_review"] = "partial"
