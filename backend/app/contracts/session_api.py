"""DTO HTTP cho các route của Lộc: phiên, báo cáo, cấu hình, /dev (Phan_cong §4, §6.1).

Không phải dữ liệu giữa các module, chỉ là hình dạng response để sinh type frontend.
"""

from datetime import datetime
from typing import Any

from app.contracts.base import ContractModel
from app.contracts.calc import CalculationResult
from app.contracts.classification import Classification
from app.contracts.enums import LenderKind
from app.contracts.extraction import ExtractionResult
from app.contracts.loan import ConfirmEdits, ConfirmedLoanInfo
from app.contracts.report import AggregatedResult, Report
from app.contracts.upload_limits import MAX_UPLOAD_MB, MAX_UPLOAD_PAGES


class SessionCreated(ContractModel):
    session_id: str
    expires_at: datetime
    ttl_min: int


class SessionInfo(ContractModel):
    session_id: str
    status: str
    expires_at: datetime
    has_extraction: bool
    has_confirmed: bool
    confirmed_version: int | None
    report_ready: bool
    """Đã có Report khớp bản confirmed hiện tại (input_hash)."""


class StepTiming(ContractModel):
    """Một lần chạy một bước của pipeline. Không chứa nội dung hợp đồng."""

    step: str
    """ingest | extraction | classify | confirm | clause_analysis | clause_wait | rule_engine |
    aggregate | explain | output_guard | report"""
    started_at: datetime
    duration_ms: float
    ok: bool
    error_code: str | None = None
    generation: int
    """Lượt upload/đọc ảnh mà bước này thuộc về (Session.generation)."""


class SessionTimings(ContractModel):
    """Số liệu thời gian theo phiên (A2): phục vụ đo hiệu năng và màn hình tiến độ."""

    session_id: str
    status: str
    steps: list[StepTiming] = []
    truncated: bool = False
    """True nếu đã bỏ bớt bản ghi cũ vì vượt giới hạn lưu trong phiên."""


class ProgressEvent(ContractModel):
    """Một sự kiện tiến độ khi đọc hợp đồng. Chỉ mã và số đo, không có nội dung hợp đồng.

    `code`: start | llm_start | llm_result | llm_wait | validate | repair | isolated | classify
    | done | failed. Giao diện tự dịch mã sang câu tiếng Việt (không dùng LLM).
    """

    at: datetime
    code: str
    step: str | None = None
    """read_page | extract | extract_facts (bước gọi AI đang chạy)."""
    model: str | None = None
    fallback_index: int | None = None
    """0 = dịch vụ chính, 1–2 = dịch vụ dự phòng."""
    outcome: str | None = None
    """llm_result: accepted hoặc mã lỗi (LLM_TIMEOUT, LLM_API_ERROR…)."""
    ms: int | None = None
    attempt: int | None = None
    pages: int | None = None
    count: int | None = None
    """isolated: số trường cần đối chiếu; llm_wait: số giây chờ."""
    error_code: str | None = None


class SessionProgress(ContractModel):
    """Tiến độ đọc hợp đồng theo thời gian thực, cho khung "hệ thống đang làm gì"."""

    session_id: str
    status: str
    generation: int
    server_time: datetime
    """Giờ máy chủ: giao diện dùng để biết máy chủ vẫn phản hồi và tính thời gian từng bước."""
    events: list[ProgressEvent] = []


class AppConfig(ContractModel):
    session_ttl_min: int
    max_pages: int = MAX_UPLOAD_PAGES
    max_upload_mb: int = MAX_UPLOAD_MB
    extraction_mode: str
    llm_provider: str
    dev_endpoints: bool


class DevCase(ContractModel):
    case_id: str
    has_confirmed: bool
    has_expected: bool
    readme: str | None = None


class DevAnalyzeRequest(ContractModel):
    """Một trong hai: `case_id` (lấy fixture) hoặc bộ object tự gửi."""

    case_id: str | None = None
    lender_kind: LenderKind | None = None
    """Chỉ với case_id: phân loại lại với loại bên cho vay khác."""
    extraction: ExtractionResult | None = None
    classification: Classification | None = None
    confirmed: ConfirmedLoanInfo | None = None
    edits: ConfirmEdits | None = None
    """Chỉ với case_id và khi không có confirmed.json: dùng để chạy confirm."""
    clause_response: dict[str, Any] | None = None
    """Response LLM #2 giả (dạng ClauseAnalysisOutput). null = lấy từ fixture
    nếu có, không thì rỗng."""


class DevAnalyzeResponse(ContractModel):
    classification: Classification
    calculation: CalculationResult | None
    aggregated: AggregatedResult
    report: Report
    expected: dict[str, Any] | None = None
    mismatches: list[str] = []
    """So với expected_analysis.json của case (nếu có)."""
