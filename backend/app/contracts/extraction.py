"""Module extraction: ExtractionResult và các khối con (Data_Contracts §4).

Dữ liệu CHƯA được tin: LLM đọc ra, code chuẩn hóa và kiểm tra, người dùng chưa duyệt.
Các khối giá trị (`Term`, `InterestTerms`, `PenaltyTerms`, `PrepaymentTerms`, `SignatureBlocks`)
là bất biến vì `ConfirmedLoanInfo` dùng lại chúng.
"""

from datetime import datetime
from typing import Annotated

from pydantic import Field, model_validator

from app.contracts.base import SCHEMA_VERSION, ContractModel, FrozenContractModel, SchemaVersion
from app.contracts.common import Confidence, Date, Evidence, FieldValue, Money, Path, Rate
from app.contracts.document_structure import SourceFact, SourceUnit
from app.contracts.enums import (
    AmountBase,
    ClauseKind,
    DocumentKind,
    InconsistencyType,
    InterestKind,
    InterestMethod,
    LenderKind,
    MissingReason,
    MoneyAmountKind,
    MoneyNature,
    MoneyTiming,
    Party,
    PenaltyKind,
    PeriodUnit,
    PrepaymentFeeKind,
    PrincipalRepayment,
    SignalCode,
    SignatureBlock,
    TriState,
)
from app.contracts.reading import PageReading


def _require(obj: object, names: tuple[str, ...], when: str) -> None:
    missing = [n for n in names if getattr(obj, n) is None]
    if missing:
        raise ValueError(f"{when} cần có {missing}")


# ── §4.3 Các khối giá trị ──


class Term(FrozenContractModel):
    count: Annotated[int, Field(ge=1)]
    unit: PeriodUnit
    end_date: Date | None = None


class InterestTerms(FrozenContractModel):
    kind: InterestKind
    rate: Rate | None = None
    """Khi kind=rate: tỷ lệ mỗi kỳ ("1%/tháng" → "0.01", period=month)."""
    amount: Money | None = None
    per_principal: Annotated[int, Field(gt=0)] | None = None
    """Khi kind=amount_per_unit: "2.000đ/triệu/ngày" → amount=2000, per_principal=1000000."""
    period: PeriodUnit | None = None
    method: InterestMethod
    base: AmountBase
    total_amount: Money | None = None
    """Khi kind=lump_sum."""

    @model_validator(mode="after")
    def _check_kind(self) -> "InterestTerms":
        if self.kind is InterestKind.RATE:
            _require(self, ("rate", "period"), "kind=rate")
        elif self.kind is InterestKind.AMOUNT_PER_UNIT:
            _require(self, ("amount", "per_principal", "period"), "kind=amount_per_unit")
        elif self.kind is InterestKind.LUMP_SUM:
            _require(self, ("total_amount",), "kind=lump_sum")
        return self


class ScheduleItem(ContractModel):
    due: Date | None
    """null khi hợp đồng chỉ ghi "sau 30 ngày"."""
    amount: Money
    """Chỉ gốc + lãi (§0.4). Phí gộp không tách được thì vẫn để ở đây và ghi inconsistency."""
    principal_part: Money | None = None
    interest_part: Money | None = None


class ScheduleRule(ContractModel):
    frequency: PeriodUnit
    count: Annotated[int, Field(ge=1)]
    amount_per_installment: Money | None = None
    first_due: Date | None = None
    principal: PrincipalRepayment


class Repayment(ContractModel):
    """Có `schedule`, `rule` hoặc cả hai."""

    schedule: list[ScheduleItem] | None = None
    rule: ScheduleRule | None = None

    @model_validator(mode="after")
    def _at_least_one(self) -> "Repayment":
        if self.schedule is None and self.rule is None:
            raise ValueError("Repayment cần schedule hoặc rule")
        return self


class PenaltyTerms(FrozenContractModel):
    """Dùng cho cả lãi chậm trả và phạt vi phạm."""

    kind: PenaltyKind
    rate: Rate | None = None
    amount: Money | None = None
    period: PeriodUnit | None = None
    """null = phạt một lần."""
    base: AmountBase

    @model_validator(mode="after")
    def _check_kind(self) -> "PenaltyTerms":
        if self.kind is PenaltyKind.RATE:
            _require(self, ("rate",), "kind=rate")
        else:
            _require(self, ("amount",), "kind=fixed_amount")
        return self


class PrepaymentTerms(FrozenContractModel):
    allowed: TriState
    fee_kind: PrepaymentFeeKind
    fee_rate: Rate | None = None
    fee_amount: Money | None = None
    base: AmountBase | None = None
    notice_days: Annotated[int, Field(ge=0)] | None = None

    @model_validator(mode="after")
    def _check_kind(self) -> "PrepaymentTerms":
        if self.fee_kind is PrepaymentFeeKind.RATE:
            _require(self, ("fee_rate",), "fee_kind=rate")
        elif self.fee_kind is PrepaymentFeeKind.FIXED_AMOUNT:
            _require(self, ("fee_amount",), "fee_kind=fixed_amount")
        return self


class SignatureBlocks(FrozenContractModel):
    """Có Ô KÝ cho từng bên không. Người vay chưa ký là bình thường."""

    lender: SignatureBlock
    borrower: SignatureBlock


class Fields(ContractModel):
    """§4.3. Mọi trường đều là FieldValue và đều bắt buộc có mặt."""

    principal_stated: FieldValue[Money]
    principal_in_words: FieldValue[str]
    amount_received: FieldValue[Money]
    disbursement_date: FieldValue[Date]
    term: FieldValue[Term]
    interest: FieldValue[InterestTerms]
    repayment: FieldValue[Repayment]
    late_interest: FieldValue[PenaltyTerms]
    breach_penalty: FieldValue[PenaltyTerms]
    prepayment: FieldValue[PrepaymentTerms]
    signature_blocks: FieldValue[SignatureBlocks]


# ── §4.2 Document và các bên ──


class Document(ContractModel):
    kind: FieldValue[DocumentKind]
    title_text: str | None
    currency: FieldValue[str]
    """"VND"; khác VND thì classify dừng sớm."""


class LenderParty(ContractModel):
    name: FieldValue[str]
    kind_hint: FieldValue[LenderKind]
    id_number_present: bool
    """KHÔNG trích số CCCD / số điện thoại (Q7), chỉ giữ cờ."""


class BorrowerParty(ContractModel):
    name: FieldValue[str]
    id_number_present: bool


class Parties(ContractModel):
    lender: LenderParty
    borrower: BorrowerParty


# ── §4.4 MoneyItem ──


class MoneyItemData(ContractModel):
    """Mọi trường của MoneyItem trừ `id`.

    Dùng trực tiếp ở `UnaccountedDecision.money_item` (Data_Contracts §6: "không có id").
    Các trường đánh dấu ✔ ở §4.4 quyết định chi phí vay, màn Confirm phải bắt xác nhận.
    """

    label_in_contract: str
    raw_text: str
    evidence: Evidence
    amount_kind: MoneyAmountKind
    amount: Money | None = None
    """Số tiền MỖI LẦN, khi amount_kind=fixed."""
    percent: Rate | None = None
    percent_base: AmountBase | None = None
    payer: Party  # ✔
    payee: Party  # ✔
    mandatory: TriState  # ✔
    payee_designated_by_lender: TriState | None = None  # ✔ chỉ khi payee=third_party
    timing: MoneyTiming  # ✔
    frequency: PeriodUnit | None = None
    occurrences: Annotated[int, Field(ge=1)] | None = None
    deducted_from_disbursement: TriState
    refundable: TriState  # ✔
    nature: MoneyNature
    """Chỉ là gợi ý của LLM để giải thích, KHÔNG ảnh hưởng tính toán."""
    nature_reason: str
    confidence: Confidence

    @model_validator(mode="after")
    def _check(self) -> "MoneyItemData":
        if self.amount_kind is MoneyAmountKind.PERCENT_OF_BASE:
            _require(self, ("percent", "percent_base"), "amount_kind=percent_of_base")
        if self.payee is not Party.THIRD_PARTY and self.payee_designated_by_lender is not None:
            raise ValueError("payee_designated_by_lender chỉ dùng khi payee=third_party")
        return self


class MoneyItem(MoneyItemData):
    id: str
    """`m1`, `m2`…"""


# ── §4.5 Clause ──


class Clause(ContractModel):
    id: str
    """`c0`, `c1`…, `c_sig`, `c_note1`…"""
    kind: ClauseKind
    pages: Annotated[list[Annotated[int, Field(ge=1)]], Field(min_length=1)]
    heading: str | None = None
    text: str
    """Văn bản đã che dữ liệu cá nhân: CCCD → [CCCD], số điện thoại → [SĐT]."""


# ── §4.6 Ba danh sách vấn đề dữ liệu (code sinh) ──


class MissingItem(ContractModel):
    field: Path
    reason: MissingReason
    impact_code: str


class Inconsistency(ContractModel):
    type: InconsistencyType
    fields: list[Path]
    detail_code: str


class UnaccountedAmount(ContractModel):
    id: str
    """`u1`, `u2`…"""
    raw_text: str
    amount: Money | None
    page: Annotated[int, Field(ge=1)]
    clause_id: str
    context: str


# ── §4.7 Signal ──


class Signal(ContractModel):
    code: SignalCode
    evidence: Evidence


# ── §4.1 Khung tổng ──


class ExtractionMeta(ContractModel):
    model: str
    prompt_version: str
    created_at: datetime
    llm_metrics: list[dict] = Field(default_factory=list)
    """Mỗi lượt gọi LLM ở bước trích dữ kiện: step, model, fallback_index, outcome, phase, ms,
    prompt/completion/reasoning tokens. Không có nội dung. Lượt đọc từng trang nằm ở
    PageReading.reader_metrics."""


class ExtractionRecovery(ContractModel):
    evidence: Evidence | None = None
    field: str
    issue_codes: list[str]
    page: int | None = None
    """Only safe diagnostic metadata; failed values are never exposed as facts."""


class ExtractionResult(ContractModel):
    schema_version: SchemaVersion = SCHEMA_VERSION
    extraction_id: str
    meta: ExtractionMeta
    document: Document
    parties: Parties
    fields: Fields
    money_items: list[MoneyItem] = []
    clauses: list[Clause]
    missing: list[MissingItem] = []
    inconsistencies: list[Inconsistency] = []
    unaccounted_amounts: list[UnaccountedAmount] = []
    contract_type_signals: list[Signal] = []
    page_readings: list[PageReading] = []
    recovery_issues: list[ExtractionRecovery] = []
    """Fields rejected after bounded repair; source text and valid fields remain available."""
    source_units: list[SourceUnit] = []
    source_facts: list[SourceFact] = []
    evidence_review_pages: list[int] = []
    """Pages with uncertain transcribed lines (Vision/PDF), not proof of a legal defect."""

    @model_validator(mode="after")
    def _check_ids(self) -> "ExtractionResult":
        for name, ids in (
            ("clauses", [c.id for c in self.clauses]),
            ("money_items", [m.id for m in self.money_items]),
            ("unaccounted_amounts", [u.id for u in self.unaccounted_amounts]),
        ):
            if len(ids) != len(set(ids)):
                raise ValueError(f"ID trùng trong {name}")
        return self
