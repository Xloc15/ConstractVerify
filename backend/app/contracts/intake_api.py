"""HTTP DTOs and pipeline port for Hưng routes; implementation belongs to Lộc."""

from dataclasses import dataclass
from typing import Literal, Protocol

from pydantic import Field

from app.contracts.base import ContractModel
from app.contracts.classification import Classification, LenderKind
from app.contracts.extraction import ExtractionResult
from app.contracts.ingest import PageQuality
from app.contracts.loan import ConfirmEdits, ConfirmedLoanInfo


@dataclass(frozen=True)
class UploadPayload:
    filename: str
    content: bytes


class IntakeSnapshot(ContractModel):
    schema_version: str = "1.0"
    session_id: str
    status: Literal["uploaded", "extracting", "ready", "out_of_scope", "confirmed", "failed"]
    extraction: ExtractionResult | None = None
    classification: Classification | None = None
    confirmed: ConfirmedLoanInfo | None = None
    draft: ConfirmEdits | None = None
    draft_revision: int = 0
    saved_edits: ConfirmEdits | None = None
    # Only relative URLs to session-authorized image endpoints; no disk paths.
    page_urls: list[str] = Field(default_factory=list)
    page_quality: list[PageQuality] = Field(default_factory=list)
    contract_type: Literal["loan", "rental_housing"] = "loan"
    """ADR 0005: phiên thuê nhà dùng GET /rental cho dữ liệu chi tiết; trường này để giao diện
    chọn đúng màn Kiểm tra số liệu."""
    confirmed_hash: str | None = None
    """Hash số liệu đã xác nhận (vay hoặc thuê nhà): màn Báo cáo dùng để chống báo cáo cũ."""


class ExtractRequest(ContractModel):
    lender_kind: LenderKind
    contract_type: Literal["loan", "rental_housing"] = "loan"


class IntakePipeline(Protocol):
    def upload(
        self, session_id: str, files: list[UploadPayload], order: list[int]
    ) -> IntakeSnapshot: ...
    def extract(
        self, session_id: str, lender_kind: LenderKind, contract_type: str = "loan"
    ) -> IntakeSnapshot: ...
    def snapshot(self, session_id: str) -> IntakeSnapshot: ...
    def save_draft(self, session_id: str, edits: ConfirmEdits, revision: int) -> IntakeSnapshot: ...
    def review(self, session_id: str, edits: ConfirmEdits): ...
    def confirm(self, session_id: str, edits: ConfirmEdits) -> IntakeSnapshot: ...
