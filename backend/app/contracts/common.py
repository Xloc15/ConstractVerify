from datetime import date
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BeforeValidator, ConfigDict, Field, model_validator

from app.contracts.base import ContractModel


def decimal_input(value):
    if not isinstance(value, (str, Decimal)):
        raise ValueError("Rate must be a decimal string, never float")
    result = Decimal(value)
    if not result.is_finite():
        raise ValueError("Rate must be finite")
    return result


Money = Annotated[int, Field(strict=True, ge=0, le=100_000_000_000)]
Rate = Annotated[Decimal, BeforeValidator(decimal_input), Field(ge=0)]
FieldStatus = Literal["found", "not_stated", "unreadable", "ambiguous"]
TriState = Literal["yes", "no", "unclear"]
PeriodUnit = Literal["day", "week", "month", "year"]
Party = Literal["borrower", "lender", "third_party", "unknown"]
AmountBase = Literal[
    "principal_stated", "amount_received", "outstanding", "overdue_amount", "unknown"
]
MoneyTiming = Literal["at_disbursement", "periodic", "at_maturity", "on_event"]
ValueSource = Literal["extracted", "user_edited", "derived"]


class Evidence(ContractModel):
    page: int = Field(ge=1)
    clause_id: str
    quote: str | None = None
    bbox: None = None


class FieldValue[T](ContractModel):
    value: T | None = None
    status: FieldStatus = "not_stated"
    raw_text: str | None = None
    confidence: float | None = Field(default=None, ge=0, le=1)
    evidence: Evidence | None = None

    @model_validator(mode="after")
    def coherent(self):
        if self.status == "found" and any(
            v is None for v in (self.value, self.raw_text, self.evidence)
        ):
            raise ValueError("found requires value, raw_text and evidence")
        if self.status == "not_stated" and any(
            v is not None for v in (self.value, self.raw_text, self.evidence)
        ):
            raise ValueError("not_stated must have null value, text and evidence")
        if self.status == "unreadable" and (self.value is not None or self.evidence is None):
            raise ValueError("unreadable requires evidence and null value")
        if self.status == "ambiguous" and (self.raw_text is None or self.evidence is None):
            raise ValueError("ambiguous requires text and evidence")
        return self


class ConfirmedValue[T](ContractModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    value: T | None = None
    source: ValueSource = "extracted"
    original_status: FieldStatus = "not_stated"
    confirmed: bool = False

    @model_validator(mode="after")
    def accepted_derived(self):
        if self.source == "derived" and not self.confirmed:
            raise ValueError("Derived value requires explicit confirmation")
        return self


class Term(ContractModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    count: int = Field(gt=0, le=1200)
    unit: PeriodUnit
    end_date: date | None = None


class InterestTerms(ContractModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    kind: Literal["rate", "amount_per_unit", "lump_sum", "none"]
    rate: Rate | None = None
    amount: Money | None = None
    per_principal: Money | None = None
    period: PeriodUnit | None = None
    method: Literal["on_initial", "on_outstanding", "compound", "unknown"] = "unknown"
    base: AmountBase = "unknown"
    total_amount: Money | None = None

    @model_validator(mode="after")
    def complete_kind(self):
        if self.kind == "rate" and (self.rate is None or self.period is None):
            raise ValueError("Rate interest needs rate and period")
        if self.kind == "amount_per_unit" and (
            self.amount is None or not self.per_principal or self.period is None
        ):
            raise ValueError("Amount interest needs amount, positive base and period")
        if self.kind == "lump_sum" and self.total_amount is None:
            raise ValueError("Lump sum requires total interest amount")
        return self


class ScheduleItem(ContractModel):
    due: date | None = None
    amount: Money
    principal_part: Money | None = None
    interest_part: Money | None = None


class ScheduleRule(ContractModel):
    frequency: PeriodUnit
    count: int = Field(gt=0, le=3660)
    amount_per_installment: Money | None = None
    first_due: date | None = None
    principal: Literal["at_maturity", "installments", "unknown"] = "unknown"


class Repayment(ContractModel):
    schedule: list[ScheduleItem] | None = None
    rule: ScheduleRule | None = None


class PenaltyTerms(ContractModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    kind: Literal["rate", "fixed_amount"]
    rate: Rate | None = None
    amount: Money | None = None
    period: PeriodUnit | None = None
    base: AmountBase = "unknown"

    @model_validator(mode="after")
    def valid_kind(self):
        if self.kind == "rate" and self.rate is None:
            raise ValueError("Rate penalty requires rate")
        if self.kind == "fixed_amount" and self.amount is None:
            raise ValueError("Fixed penalty requires amount")
        return self


class PrepaymentTerms(ContractModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    allowed: TriState = "unclear"
    fee_kind: Literal["none", "rate", "fixed_amount"] = "none"
    fee_rate: Rate | None = None
    fee_amount: Money | None = None
    base: AmountBase | None = None
    notice_days: int | None = Field(default=None, ge=0)

    @model_validator(mode="after")
    def valid_fee(self):
        if self.fee_kind == "rate" and self.fee_rate is None:
            raise ValueError("Rate prepayment requires fee_rate")
        if self.fee_kind == "fixed_amount" and self.fee_amount is None:
            raise ValueError("Fixed prepayment requires fee_amount")
        return self


class SignatureBlocks(ContractModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    lender: Literal["present", "absent", "unclear"] = "unclear"
    borrower: Literal["present", "absent", "unclear"] = "unclear"
