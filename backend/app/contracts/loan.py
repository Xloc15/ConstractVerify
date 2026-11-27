from datetime import date
from typing import Any, Literal

from pydantic import ConfigDict, Field

from app.contracts.base import ContractModel
from app.contracts.classification import LenderKind
from app.contracts.common import (
    ConfirmedValue,
    InterestTerms,
    Money,
    MoneyTiming,
    Party,
    PenaltyTerms,
    PeriodUnit,
    PrepaymentTerms,
    SignatureBlocks,
    Term,
    TriState,
    ValueSource,
)
from app.contracts.extraction import MoneyItem


class MoneyItemDecision(ContractModel):
    id: str
    payer: Party
    payee: Party
    mandatory: TriState
    payee_designated_by_lender: TriState | None = None
    refundable: TriState
    deducted_from_disbursement: TriState
    timing: MoneyTiming
    frequency: PeriodUnit | None = None
    amount: Money | None = None
    occurrences: int | None = Field(default=None, gt=0, le=3660)


class UnaccountedDecision(ContractModel):
    id: str
    action: Literal["ignore", "add_as_money_item", "part_of_field"]
    money_item: MoneyItem | None = None
    field: str | None = None
    reason: str = ""


class ConfirmEdits(ContractModel):
    schema_version: str = "1.0"
    extraction_id: str
    based_on_version: int | None = None
    lender_kind: LenderKind | None = None
    field_overrides: dict[str, Any] = Field(default_factory=dict)
    money_item_decisions: list[MoneyItemDecision] = Field(default_factory=list)
    unaccounted_decisions: list[UnaccountedDecision] = Field(default_factory=list)
    confirmed_derived: list[str] = Field(default_factory=list)
    acknowledged_warnings: list[str] = Field(default_factory=list)


class Presence(ContractModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    lender: bool
    borrower: bool


class ConfirmedScheduleItem(ContractModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    due: date
    amount: Money
    principal_part: Money | None = None
    interest_part: Money | None = None


class ConfirmedSchedule(ContractModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    source: ValueSource
    items: tuple[ConfirmedScheduleItem, ...] = ()


class ConfirmedMoneyItem(ContractModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    id: str
    label: str
    amount: Money
    dates: tuple[date, ...] = ()
    payer: Party
    payee: Party
    mandatory: TriState
    payee_designated_by_lender: TriState | None = None
    refundable: TriState
    deducted_from_disbursement: bool
    timing: MoneyTiming
    source: ValueSource


class Unresolved(ContractModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    field: str
    reason: str
    blocks_calculation: bool


class ConfirmedLoanInfo(ContractModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    schema_version: str = "1.0"
    version: int
    hash: str
    extraction_id: str
    classification_hash: str
    lender_kind: ConfirmedValue[LenderKind]
    parties_present: Presence
    id_number_present: Presence
    principal_stated: ConfirmedValue[Money]
    amount_received: ConfirmedValue[Money]
    disbursement_date: ConfirmedValue[date]
    term: ConfirmedValue[Term]
    stated_interest: ConfirmedValue[InterestTerms]
    repayment_schedule: ConfirmedSchedule
    money_items: tuple[ConfirmedMoneyItem, ...] = ()
    late_interest: ConfirmedValue[PenaltyTerms]
    breach_penalty: ConfirmedValue[PenaltyTerms]
    prepayment: ConfirmedValue[PrepaymentTerms]
    signature_blocks: ConfirmedValue[SignatureBlocks]
    unresolved: tuple[Unresolved, ...] = ()
