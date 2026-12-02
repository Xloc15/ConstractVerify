"""Source acquisition audit, independent of semantic/legal analysis coverage."""

from typing import Literal

from pydantic import Field

from app.contracts.base import ContractModel


class PageReadSummary(ContractModel):
    page: int
    method: Literal["pdf_text", "ocr"]
    sha256: str
    characters: int
    clause_ids: list[str] = Field(default_factory=list)
    article_labels: list[str] = Field(default_factory=list)
    quality_issues: list[str] = Field(default_factory=list)


class PageReading(PageReadSummary):
    raw_text: str
    """Uncorrected reader output, with the same PII masking as clauses."""
    uncertain_lines: list[str] = Field(default_factory=list)
