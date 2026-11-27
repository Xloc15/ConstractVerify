"""Module classify: Classification và enum loại bên cho vay."""

from enum import StrEnum

from app.contracts.base import ContractModel


class LenderKind(StrEnum):
    """Data_Contracts §1 (đã chốt)."""

    INDIVIDUAL = "individual"
    PAWN_SHOP = "pawn_shop"
    APP_LENDER = "app_lender"
    CREDIT_INSTITUTION = "credit_institution"
    UNKNOWN = "unknown"


class Classification(ContractModel):
    """Data_Contracts §5. TODO ngày 1: điền trường."""
