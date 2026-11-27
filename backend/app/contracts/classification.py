"""Module classify: Classification và enum loại bên cho vay."""

from enum import StrEnum
from typing import Literal

from pydantic import ConfigDict, model_validator

from app.contracts.base import ContractModel


class LenderKind(StrEnum):
    """Data_Contracts §1 (đã chốt)."""

    INDIVIDUAL = "individual"
    PAWN_SHOP = "pawn_shop"
    APP_LENDER = "app_lender"
    CREDIT_INSTITUTION = "credit_institution"
    UNKNOWN = "unknown"


class Classification(ContractModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    schema_version: str = "1.0"
    document_kind: Literal["loan_contract", "not_a_loan", "unclear"]
    lender_kind_user: LenderKind
    lender_kind: LenderKind
    scope: Literal["in_scope", "out_of_scope", "needs_verification"]
    rule_set: Literal["civil_loan"] | None
    conflict: bool = False
    reason_codes: tuple[str, ...] = ()
    input_hash: str

    @model_validator(mode="after")
    def scope_rule(self):
        if (self.scope == "out_of_scope") != (self.rule_set is None):
            raise ValueError("Only out_of_scope has null rule_set")
        return self
