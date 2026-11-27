from datetime import date, datetime
from typing import Literal

from pydantic import Field, model_validator

from app.contracts.base import ContractModel
from app.contracts.classification import LenderKind
from app.contracts.common import (
    AmountBase,
    Evidence,
    FieldValue,
    InterestTerms,
    Money,
    MoneyTiming,
    Party,
    PenaltyTerms,
    PeriodUnit,
    PrepaymentTerms,
    Rate,
    Repayment,
    SignatureBlocks,
    Term,
    TriState,
)


class Clause(ContractModel):
    id: str
    kind: Literal["preamble", "article", "signature_area", "note"]
    pages: list[int] = Field(min_length=1)
    heading: str | None = None
    text: str


class Document(ContractModel):
    kind: FieldValue[Literal["loan_contract", "not_a_loan", "unclear"]] = Field(
        default_factory=FieldValue
    )
    title_text: str | None = None
    currency: FieldValue[str] = Field(default_factory=FieldValue)


class Borrower(ContractModel):
    name: FieldValue[str] = Field(default_factory=FieldValue)
    id_number_present: bool = False


class Lender(Borrower):
    kind_hint: FieldValue[LenderKind] = Field(default_factory=FieldValue)


class Parties(ContractModel):
    lender: Lender = Field(default_factory=Lender)
    borrower: Borrower = Field(default_factory=Borrower)


class Fields(ContractModel):
    principal_stated: FieldValue[Money] = Field(default_factory=FieldValue)
    principal_in_words: FieldValue[str] = Field(default_factory=FieldValue)
    amount_received: FieldValue[Money] = Field(default_factory=FieldValue)
    disbursement_date: FieldValue[date] = Field(default_factory=FieldValue)
    term: FieldValue[Term] = Field(default_factory=FieldValue)
    interest: FieldValue[InterestTerms] = Field(default_factory=FieldValue)
    repayment: FieldValue[Repayment] = Field(default_factory=FieldValue)
    late_interest: FieldValue[PenaltyTerms] = Field(default_factory=FieldValue)
    breach_penalty: FieldValue[PenaltyTerms] = Field(default_factory=FieldValue)
    prepayment: FieldValue[PrepaymentTerms] = Field(default_factory=FieldValue)
    signature_blocks: FieldValue[SignatureBlocks] = Field(default_factory=FieldValue)


class MoneyItem(ContractModel):
    id: str
    label_in_contract: str
    raw_text: str
    evidence: Evidence
    amount_kind: Literal["fixed", "percent_of_base"]
    amount: Money | None = None
    percent: Rate | None = None
    percent_base: AmountBase | None = None
    payer: Party = "unknown"
    payee: Party = "unknown"
    mandatory: TriState = "unclear"
    payee_designated_by_lender: TriState | None = None
    timing: MoneyTiming
    frequency: PeriodUnit | None = None
    occurrences: int | None = Field(default=None, gt=0, le=3660)
    deducted_from_disbursement: TriState = "unclear"
    refundable: TriState = "unclear"
    nature: Literal[
        "disguised_interest", "collateral_deposit", "third_party_fee", "service_fee", "unknown"
    ] = "unknown"
    nature_reason: str = ""
    confidence: float = Field(default=0, ge=0, le=1)

    @model_validator(mode="after")
    def amount_type(self):
        if self.amount_kind == "fixed" and self.amount is None:
            raise ValueError("Fixed item requires amount")
        if self.amount_kind == "percent_of_base" and (
            self.percent is None or self.percent_base is None
        ):
            raise ValueError("Percent item requires rate and base")
        return self


class Signal(ContractModel):
    code: Literal[
        "credit_institution_name",
        "credit_license",
        "pawn_business",
        "business_registration",
        "app_platform",
        "foreign_currency_or_gold",
    ]
    evidence: Evidence


class MissingItem(ContractModel):
    field: str
    reason: Literal["not_stated", "unreadable", "ambiguous"]
    impact_code: str


class Inconsistency(ContractModel):
    type: Literal[
        "words_vs_digits",
        "stated_vs_received",
        "term_vs_schedule",
        "schedule_sum_mismatch",
        "fee_bundled_in_schedule",
        "other",
    ]
    fields: list[str]
    detail_code: str


class UnaccountedAmount(ContractModel):
    id: str
    raw_text: str
    amount: Money | None = None
    page: int
    clause_id: str
    context: str


class ExtractionMeta(ContractModel):
    model: str
    prompt_version: str
    created_at: datetime


class ExtractionResult(ContractModel):
    schema_version: str = "1.0"
    extraction_id: str
    meta: ExtractionMeta
    document: Document
    parties: Parties
    fields: Fields
    money_items: list[MoneyItem] = Field(default_factory=list)
    clauses: list[Clause]
    missing: list[MissingItem] = Field(default_factory=list)
    inconsistencies: list[Inconsistency] = Field(default_factory=list)
    unaccounted_amounts: list[UnaccountedAmount] = Field(default_factory=list)
    contract_type_signals: list[Signal] = Field(default_factory=list)

    @model_validator(mode="after")
    def references(self):
        clauses = {c.id: c for c in self.clauses}
        if len(clauses) != len(self.clauses):
            raise ValueError("Duplicate clause ID")
        if len({m.id for m in self.money_items}) != len(self.money_items):
            raise ValueError("Duplicate money item ID")

        def walk(value):
            if isinstance(value, dict):
                if "clause_id" in value and "quote" in value:
                    clause = clauses.get(value["clause_id"])
                    if clause is None or value["page"] not in clause.pages:
                        raise ValueError("Evidence references missing clause/page")
                    if value["quote"] is not None and value["quote"] not in clause.text:
                        raise ValueError("Evidence quote is not in clause")
                for item in value.values():
                    walk(item)
            elif isinstance(value, list):
                for item in value:
                    walk(item)

        walk(self.model_dump())
        return self
