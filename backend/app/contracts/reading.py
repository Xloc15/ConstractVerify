"""Source acquisition audit, independent of semantic/legal analysis coverage."""

from typing import Literal

from pydantic import Field

from app.contracts.base import ContractModel


class PageReadSummary(ContractModel):
    page: int
    method: Literal["pdf_text", "ocr", "vision"]
    """`ocr` đã ngừng dùng (OCR local bị gỡ 02/12/2026); chỉ giữ để đọc metadata/replay cũ.
    Runtime chỉ sinh `pdf_text` hoặc `vision`."""
    sha256: str
    characters: int
    clause_ids: list[str] = Field(default_factory=list)
    article_labels: list[str] = Field(default_factory=list)
    quality_issues: list[str] = Field(default_factory=list)
    reader_attempts: list[str] = Field(default_factory=list)
    cache_hit: bool = False
    reader_metrics: list[dict] = Field(default_factory=list)
    reader_model: str | None = None
    image_sha256: str | None = None
    reader_prompt_version: str | None = None


class PageReading(PageReadSummary):
    raw_text: str
    """Uncorrected reader output, with the same PII masking as clauses."""
    uncertain_lines: list[str] = Field(default_factory=list)
