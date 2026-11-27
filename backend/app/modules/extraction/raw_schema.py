from pydantic import Field

from app.contracts.base import ContractModel
from app.contracts.extraction import Clause, Document, Fields, MoneyItem, Parties, Signal


class VisionExtraction(ContractModel):
    document: Document
    parties: Parties
    fields: Fields
    money_items: list[MoneyItem] = Field(default_factory=list)
    clauses: list[Clause]
    contract_type_signals: list[Signal] = Field(default_factory=list)
