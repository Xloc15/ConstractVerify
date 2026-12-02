"""Module confirm: ConfirmEdits và ConfirmedLoanInfo (Data_Contracts §6, §7).

Các invariant I1–I5 ở §7 là kiểm tra của MODULE `confirm` (trả lỗi có mã cho người dùng),
không đặt ở đây. Contract chỉ ép ràng buộc về KIỂU: `derived` phải đã xác nhận (§2.3),
`payer`/`payee` không được `unknown`, ngày đến hạn bắt buộc có.
"""

from typing import Annotated, Any, ClassVar

from pydantic import Field, field_validator, model_validator

from app.contracts.base import (
    SCHEMA_VERSION,
    ContractModel,
    FrozenContractModel,
    SchemaVersion,
)
from app.contracts.common import ConfirmedValue, Date, Money, Path, Rate, canonical_hash
from app.contracts.enums import (
    AmountBase,
    LenderKind,
    MissingReason,
    MoneyAmountKind,
    MoneyTiming,
    Party,
    PeriodUnit,
    TriState,
    UnaccountedAction,
    ValueSource,
)
from app.contracts.explanation import IntakeExplanation
from app.contracts.extraction import (
    InterestTerms,
    MoneyItemData,
    PenaltyTerms,
    PrepaymentTerms,
    SignatureBlocks,
    Term,
)

# ── §6 ConfirmEdits: màn Confirm gửi lên ──


class MoneyItemDecision(ContractModel):
    """Xác nhận dữ kiện của một khoản tiền. Trường để null = giữ giá trị trích xuất."""

    id: str
    amount_kind: MoneyAmountKind | None = None
    percent: Rate | None = None
    percent_base: AmountBase | None = None
    payer: Party | None = None
    payee: Party | None = None
    mandatory: TriState | None = None
    payee_designated_by_lender: TriState | None = None
    refundable: TriState | None = None
    deducted_from_disbursement: TriState | None = None
    amount: Money | None = None
    occurrences: Annotated[int, Field(ge=1)] | None = None
    timing: MoneyTiming | None = None
    frequency: PeriodUnit | None = None
    """Khi timing=periodic: kỳ phát sinh, để code tính `ConfirmedMoneyItem.dates`."""


class UnaccountedDecision(ContractModel):
    id: str
    """ID của UnaccountedAmount (`u1`…)."""
    action: UnaccountedAction
    money_item: MoneyItemData | None = None
    """Khi action=add_as_money_item. Không có id: code `confirm` cấp id mới."""
    field: Path | None = None
    """Khi action=part_of_field."""
    reason: str = ""
    """Người dùng giải thích. Module `confirm` bắt buộc có khi action=ignore."""

    @model_validator(mode="after")
    def _check_action(self) -> "UnaccountedDecision":
        need_item = self.action is UnaccountedAction.ADD_AS_MONEY_ITEM
        need_field = self.action is UnaccountedAction.PART_OF_FIELD
        if need_item != (self.money_item is not None):
            raise ValueError("money_item bắt buộc khi và chỉ khi action=add_as_money_item")
        if need_field != (self.field is not None):
            raise ValueError("field bắt buộc khi và chỉ khi action=part_of_field")
        return self


class ConfirmEdits(ContractModel):
    """Chỉ gửi những gì người dùng sửa hoặc xác nhận."""

    schema_version: SchemaVersion = SCHEMA_VERSION
    extraction_id: str
    based_on_version: Annotated[int, Field(ge=1)] | None = None
    """Version ConfirmedLoanInfo đang sửa, để phát hiện hai lần sửa chồng nhau."""
    lender_kind: LenderKind | None = None
    manual_money_items: list[MoneyItemData] = []
    field_overrides: dict[Path, Any] = {}
    """Ví dụ `{"fields.amount_received": 8000000}`.
    Module `confirm` validate giá trị theo kiểu của trường."""
    money_item_decisions: list[MoneyItemDecision] = []
    unaccounted_decisions: list[UnaccountedDecision] = []
    confirmed_fields: list[Path] = []
    review_required: bool = False
    """HTTP always enforces explicit review; false preserves offline fixture compatibility."""
    confirmed_derived: list[Path] = []
    acknowledged_warnings: list[str] = []
    """Mã cảnh báo người dùng đã xem và chấp nhận, vd `RECEIVED_GAP_UNEXPLAINED`."""


# ── §7 ConfirmedLoanInfo: đã duyệt, đầu vào duy nhất để tính ──


class PartyFlags(FrozenContractModel):
    lender: bool
    borrower: bool


class ConfirmedScheduleItem(FrozenContractModel):
    due: Date
    """Bắt buộc (khác ScheduleItem của extraction)."""
    amount: Money
    principal_part: Money | None = None
    interest_part: Money | None = None


class ConfirmedSchedule(FrozenContractModel):
    source: ValueSource
    items: tuple[ConfirmedScheduleItem, ...]


class ConfirmedMoneyItem(FrozenContractModel):
    """Chỉ chứa DỮ KIỆN. Không có `counts_as_cost`: rule_engine quyết định (§8.2)."""

    id: str
    label: str
    amount: Money
    """Mỗi lần, đã quy từ % ra tiền."""
    dates: tuple[Date, ...]
    """Code tính sẵn từng ngày phát sinh."""
    payer: Party
    payee: Party
    mandatory: TriState
    payee_designated_by_lender: TriState | None = None
    refundable: TriState
    deducted_from_disbursement: bool
    timing: MoneyTiming
    source: ValueSource

    @field_validator("payer", "payee")
    @classmethod
    def _not_unknown(cls, v: Party) -> Party:
        if v is Party.UNKNOWN:
            raise ValueError("payer/payee không được unknown sau khi xác nhận (I5)")
        return v


class UnresolvedField(FrozenContractModel):
    field: Path
    reason: MissingReason
    blocks_calculation: bool
    """true thì không tính được lãi → legal_rate=null, rate_zone=unknown → kết luận ❓."""


class ConfirmedLoanInfo(FrozenContractModel):
    """Bất biến; mỗi lần sửa tạo version mới. `hash` không tính `version` và `hash`."""

    # Định danh
    schema_version: SchemaVersion = SCHEMA_VERSION
    version: Annotated[int, Field(ge=1)]
    hash: str
    extraction_id: str
    classification_hash: str
    # Các bên
    lender_kind: ConfirmedValue[LenderKind]
    parties_present: PartyFlags
    """Có thông tin bên đó không. KHÔNG lưu tên."""
    id_number_present: PartyFlags
    # Số liệu chính (✔ = bắt buộc để tính)
    principal_stated: ConfirmedValue[Money]  # ✔
    amount_received: ConfirmedValue[Money]  # ✔
    disbursement_date: ConfirmedValue[Date]  # ✔
    term: ConfirmedValue[Term]
    stated_interest: ConfirmedValue[InterestTerms]
    # Lịch trả
    repayment_schedule: ConfirmedSchedule  # ✔
    # Khoản tiền
    money_items: tuple[ConfirmedMoneyItem, ...] = ()
    # Điều khoản khác
    late_interest: ConfirmedValue[PenaltyTerms]
    breach_penalty: ConfirmedValue[PenaltyTerms]
    prepayment: ConfirmedValue[PrepaymentTerms]
    signature_blocks: ConfirmedValue[SignatureBlocks]
    # Còn thiếu
    unresolved: tuple[UnresolvedField, ...] = ()

    intake_explanation: IntakeExplanation | None = None
    """Code-owned XAI metadata, bound to version/hash; not an input to calculations."""

    HASH_EXCLUDE: ClassVar[set[str]] = {"version", "hash", "intake_explanation"}

    @model_validator(mode="after")
    def _explanation_binding(self):
        trace = self.intake_explanation
        if trace is not None and (
            trace.extraction_id != self.extraction_id
            or trace.confirmed_version != self.version
            or trace.confirmed_hash != self.hash
            or trace.classification_hash != self.classification_hash
            or any(
                f.extraction_id != self.extraction_id or f.confirmed_version != self.version
                for f in trace.fields
            )
            or any(c.version > self.version for c in trace.changes)
        ):
            raise ValueError("Intake explanation belongs to a different confirmation")
        return self

    def compute_hash(self) -> str:
        """Hash đúng quy ước §7. Module `confirm` gọi hàm này để điền `hash`."""
        return canonical_hash(self, exclude=self.HASH_EXCLUDE)
