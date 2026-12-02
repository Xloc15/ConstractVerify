"""Hợp đồng THUÊ NHÀ Ở (contract_type = rental_housing), ADR 0005.

Luồng giống hợp đồng vay nhưng schema riêng: đọc trang (dùng chung) → trích trường thuê nhà có
bằng chứng → người dùng xác nhận → code kiểm quy tắc + AI rà soát bẫy điều khoản → Report.
Giá trị: money/count là số nguyên, date là "YYYY-MM-DD", text là chuỗi.
"""

from datetime import date
from typing import Annotated, Literal

from pydantic import Field

from app.contracts.base import SCHEMA_VERSION, ContractModel, SchemaVersion
from app.contracts.common import Evidence, Money
from app.contracts.extraction import Clause
from app.contracts.ingest import PageQuality
from app.contracts.reading import PageReading

ContractType = Literal["loan", "rental_housing"]
DetectedType = Literal["rental_housing", "loan", "deposit_sale", "unclear"]
RentalValue = int | str | None


class RentalFieldValue(ContractModel):
    value: RentalValue = None
    status: Literal["found", "ambiguous", "not_stated"]
    evidence: Evidence | None = None
    """Câu trích do CODE lấy từ dòng nguồn mà AI chỉ ra; không phải chữ AI tự viết."""
    note: str | None = None
    """Lý do code để `ambiguous` (vd. số tiền không khớp câu trích)."""


class TypeCheck(ContractModel):
    """Kiểm tra chéo loại hợp đồng người dùng chọn với từ khóa trong văn bản (không dùng LLM)."""

    detected: DetectedType
    matches_choice: bool
    keywords: list[str] = []


class RentalExtraction(ContractModel):
    schema_version: SchemaVersion = SCHEMA_VERSION
    extraction_id: str
    contract_type: Literal["rental_housing"] = "rental_housing"
    model: str
    prompt_version: str
    clauses: list[Clause]
    fields: dict[str, RentalFieldValue]
    type_check: TypeCheck
    page_readings: list[PageReading] = []
    llm_metrics: list[dict] = []


class RentalEdits(ContractModel):
    values: dict[str, RentalValue]
    """Giá trị cuối cùng người dùng chấp nhận cho từng trường (sửa hoặc giữ nguyên)."""
    reviewed: bool
    """Đã đối chiếu với bản gốc (checkbox bắt buộc)."""
    based_on_version: int | None = None


class RentalConfirmed(ContractModel):
    schema_version: SchemaVersion = SCHEMA_VERSION
    version: Annotated[int, Field(ge=1)]
    hash: str
    extraction_id: str
    values: dict[str, RentalValue]
    sources: dict[str, Literal["extracted", "edited", "not_stated"]]


class RentalSummary(ContractModel):
    """Con số chính trên báo cáo thuê nhà (code tính từ số liệu đã xác nhận)."""

    monthly_rent: Money | None = None
    deposit: Money | None = None
    deposit_months: str | None = None
    """Tiền cọc / tiền thuê một tháng, chuỗi thập phân 1 chữ số lẻ ("2.0")."""
    term_months: int | None = None
    payment_cycle_months: int | None = None
    upfront_total: Money | None = None
    """Tiền cần có khi nhận nhà = cọc + tiền thuê kỳ đầu (nếu biết kỳ trả)."""
    start_date: date | None = None
    end_date: date | None = None
    tenant_notice_days: int | None = None
    landlord_notice_days: int | None = None
    deposit_refund_days: int | None = None


class RentalFieldSpec(ContractModel):
    """Nhãn và kiểu của một trường, lấy từ knowledge/rental (giao diện không tự định nghĩa)."""

    path: str
    label: str
    kind: Literal["money", "count", "date", "text"]
    required: bool = False


class RentalSnapshot(ContractModel):
    schema_version: str = "1.0"
    session_id: str
    status: Literal["uploaded", "extracting", "ready", "confirmed", "failed"]
    contract_type: Literal["rental_housing"] = "rental_housing"
    extraction: RentalExtraction | None = None
    confirmed: RentalConfirmed | None = None
    page_urls: list[str] = Field(default_factory=list)
    page_quality: list[PageQuality] = Field(default_factory=list)
    field_specs: list[RentalFieldSpec] = Field(default_factory=list)
