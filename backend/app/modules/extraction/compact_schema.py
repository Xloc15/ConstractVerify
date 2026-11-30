"""Small provider transport; public ExtractionResult remains unchanged."""

from typing import Literal

from pydantic import Field

from app.contracts.base import ContractModel
from app.contracts.enums import ClauseKind, SignalCode

FieldPath = Literal[
    "document.kind",
    "document.currency",
    "parties.lender.name",
    "parties.lender.kind_hint",
    "parties.borrower.name",
    "fields.principal_stated",
    "fields.principal_in_words",
    "fields.amount_received",
    "fields.disbursement_date",
    "fields.term",
    "fields.interest",
    "fields.repayment",
    "fields.late_interest",
    "fields.breach_penalty",
    "fields.prepayment",
    "fields.signature_blocks",
]


class ReadClause(ContractModel):
    page: int = Field(ge=1)
    kind: ClauseKind
    text: str = Field(min_length=1)


class ReadField(ContractModel):
    path: FieldPath
    value_json: str
    clause: int = Field(ge=1)
    quote: str = Field(min_length=1)
    status: Literal["found", "ambiguous", "unreadable"]


class ReadMoney(ContractModel):
    data_json: str
    clause: int = Field(ge=1)
    quote: str = Field(min_length=1)
    confidence: float = Field(ge=0, le=1)


class ReadSignal(ContractModel):
    code: SignalCode
    clause: int = Field(ge=1)
    quote: str = Field(min_length=1)


class CompactVision(ContractModel):
    title_text: str | None
    lender_id_number_present: bool
    borrower_id_number_present: bool
    clauses: list[ReadClause] = Field(min_length=1)
    fields: list[ReadField]
    money_items: list[ReadMoney]
    signals: list[ReadSignal]
