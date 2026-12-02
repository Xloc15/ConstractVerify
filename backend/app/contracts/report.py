"""Kết quả tổng hợp và báo cáo (Data_Contracts §9.4, §10; Kien_truc §2 mục 6–7; ADR 0003).

- AggregatedResult: aggregate tạo, chỉ chứa MÃ.
- ReportDraft: explain tạo, thêm câu chữ.
- Report: output_guard tạo; là VIEW MODEL DUY NHẤT frontend đọc ở màn Kết quả (ADR 0003),
  nên đã gộp sẵn số liệu cần hiển thị từ CalculationResult và loại finding từ AggregatedResult.
"""

from typing import Annotated, Any, Literal

from pydantic import Field

from app.contracts.base import SCHEMA_VERSION, ContractModel, SchemaVersion
from app.contracts.common import Date, Money, Rate, SignedMoney
from app.contracts.enums import (
    Action,
    BranchStatus,
    CashFlowKind,
    FindingSource,
    FindingType,
    RateZone,
    Severity,
    ValidationErrorCode,
    Verdict,
)
from app.contracts.extraction import Term
from app.contracts.finding import Finding
from app.contracts.rental import RentalSummary
from app.contracts.review import ReportObservation, ReviewObservation, ReviewSummary

# ── §9.4 AggregatedResult ──


class SkippedTrap(ContractModel):
    trap_code: str
    reason: str


class Coverage(ContractModel):
    traps_checked: Annotated[int, Field(ge=0)]
    traps_total: Annotated[int, Field(ge=0)]
    skipped: list[SkippedTrap] = []


class BranchStatuses(ContractModel):
    rule_engine: BranchStatus
    clause_analysis: BranchStatus


class AggregatedResult(ContractModel):
    schema_version: SchemaVersion = SCHEMA_VERSION
    input_hash: str
    verdict: Verdict
    verdict_reason_code: str
    """Ví dụ `RATE_CRIMINAL_LEVEL`, `OUT_OF_SCOPE_CREDIT_INSTITUTION`."""
    verdict_reason_params: dict[str, Any] = {}
    """Số liệu để điền vào câu kết luận."""
    findings: list[Finding] = []
    """Đã kiểm chứng, sắp theo severity rồi type."""
    coverage: Coverage
    branch_status: BranchStatuses
    clause_review: ReviewSummary = ReviewSummary()
    observations: list[ReviewObservation] = []


# ── Khối chữ dùng chung cho ReportDraft và Report ──


class Citation(ContractModel):
    """Do CODE dựng từ chunk_id, LLM không tự viết."""

    chunk_id: str
    label: str
    """"BLDS 2015, Điều 468, khoản 1"."""
    url: str
    title: str | None = None
    """Tiêu đề điều luật ("Lãi suất")."""
    excerpt: str | None = None
    """Nội dung căn cứ lấy nguyên từ kho tri thức, để người dùng tự đọc (XAI)."""
    verbatim: bool = False
    """True: `excerpt` là nguyên văn văn bản; False: tóm tắt, cần đối chiếu nguồn."""


class GlossaryEntry(ContractModel):
    term: str
    meaning: str
    example: str | None = None
    """Hộp ví dụ trong TermSheet (Design.md §9.3)."""


# ── §10 ReportDraft (explain) ──


class DraftFinding(ContractModel):
    finding_id: str
    title: str
    explanation: str
    impact: str
    questions_for_lender: list[str] = []
    action: Action
    citations: list[Citation] = []
    calc_text: str | None = None
    """Dòng "Cách tính" do template sinh; output_guard kiểm số rồi đưa sang ReportFinding."""


class ReportDraft(ContractModel):
    schema_version: SchemaVersion = SCHEMA_VERSION
    headline: str
    findings: list[DraftFinding] = []
    glossary: list[GlossaryEntry] = []
    disclaimer: str


# ── §10 Report (output_guard), view model theo ADR 0003 ──


class ReportNumbers(ContractModel):
    """Con số chính. null cả khối khi ca OUT_OF_SCOPE_*."""

    amount_received: Money
    total_paid: Money
    term: Term | None
    legal_rate: Rate | None
    """null khi không tính được (rate_zone=unknown)."""
    rate_zone: RateZone
    cap_multiple: Rate | None
    show_multiple: bool = False
    """Design.md D15: True → màn Kết quả hiện "gấp X lần mức cho phép" (RateMultiple),
    False → thanh so sánh (RateBar). Backend quyết theo `display.show_multiple_min`;
    frontend chỉ đọc, không tự so `cap_multiple`."""


class ReportCashFlow(ContractModel):
    date: Date
    label: str
    """Câu do template sinh ("Nhận tiền", "Trả kỳ 1"…)."""
    amount: SignedMoney
    """Nhìn từ bên cho vay như CashFlow (giải ngân âm)."""
    kind: CashFlowKind


class ReportCostItem(ContractModel):
    label: str
    amount_total: Money
    reason: str
    """Câu do template sinh từ reason_code."""


class ReportBreakdown(ContractModel):
    """Bảng tính chi tiết. null khi không có CalculationResult."""

    cashflows: list[ReportCashFlow] = []
    cost_items: list[ReportCostItem] = []
    excluded_items: list[ReportCostItem] = []
    """Khoản không tính vào chi phí vay, kèm lý do (XAI)."""


class ReportQuote(ContractModel):
    text: str
    page: Annotated[int, Field(ge=1)]
    clause_id: str
    clause_label: str | None = None
    """"Điều 5"."""
    highlights: list[str] = []
    """Chuỗi con khớp nguyên văn trong `text`, frontend bọc <mark>."""


class ReportTraceStep(ContractModel):
    """Một bước "Xem cách đánh giá" đã dựng thành câu từ template."""

    code: str
    text: str
    """Câu do template sinh; không chứa số (số nằm ở `params`, frontend tự định dạng)."""
    params: dict[str, str] = {}


class ReportFinding(ContractModel):
    """Finding (mã) + DraftFinding (chữ), đã gộp sẵn để frontend không phải join."""

    id: str
    type: FindingType
    severity: Severity
    action: Action
    title: str
    impact: str
    explanation: str
    quote: ReportQuote | None = None
    """Câu trích đầu tiên; giữ để tương thích. Danh sách đầy đủ ở `quotes`."""
    quotes: list[ReportQuote] = []
    """Mọi vị trí bằng chứng (điều kiện có thể nằm ở trang/điều khác)."""
    calc_text: str | None = None
    """Dòng "Cách tính", do template sinh, số lấy từ CalculationResult."""
    citations: list[Citation] = []
    questions_for_lender: list[str] = []
    sources: list[FindingSource] = []
    rule_id: str | None = None
    trap_code: str | None = None
    original_type: FindingType | None = None
    """Có khi phát hiện bị hạ xuống insufficient_basis."""
    validation_errors: list[ValidationErrorCode] = []
    trace: list[ReportTraceStep] = []
    """Các bước đánh giá theo thứ tự (XAI)."""


class ReportProvenance(ContractModel):
    """Báo cáo này được dựng từ dữ liệu và tri thức nào (chống dùng nhầm phiên bản)."""

    extraction_id: str | None = None
    confirmed_version: int | None = None
    confirmed_hash: str | None = None
    classification_hash: str | None = None
    rules_version: str
    rules_review_status: str


class Report(ContractModel):
    schema_version: SchemaVersion = SCHEMA_VERSION
    contract_type: Literal["loan", "rental_housing"] = "loan"
    """ADR 0005. Báo cáo thuê nhà: numbers/breakdown = null, số chính ở `rental`."""
    rental: RentalSummary | None = None
    input_hash: str
    """= ConfirmedLoanInfo.hash (ca out_of_scope: hash của Classification)."""
    verdict: Verdict
    verdict_reason_code: str
    headline: str
    disclaimer: str
    """Bắt buộc có (output_guard kiểm)."""
    branch_status: BranchStatuses
    clause_review: ReviewSummary = ReviewSummary()
    observations: list[ReportObservation] = []
    numbers: ReportNumbers | None
    breakdown: ReportBreakdown | None
    findings: list[ReportFinding] = []
    """Giữ đúng thứ tự từ AggregatedResult; frontend không sắp lại."""
    questions_for_lender: list[str] = []
    """Backend gộp từ các finding và lọc trùng (Design.md §9.3)."""
    glossary: list[GlossaryEntry] = []
    provenance: ReportProvenance | None = None
