from datetime import date
from decimal import Decimal
from typing import Literal
from pydantic import BaseModel, Field

class Payment(BaseModel):
    due: date
    amount: Decimal = Field(gt=0)

class Clause(BaseModel):
    id: str
    page: int = Field(ge=1)
    text: str

class LoanInfo(BaseModel):
    contract_type: Literal['civil_loan','pawn','app_lender','credit_institution','unknown'] = 'unknown'
    principal_stated: Decimal | None = None
    principal_stated_in_words: str | None = None
    amount_received: Decimal | None = None
    disbursement_date: date | None = None
    deductions: list[dict] = Field(default_factory=list)
    schedule: list[Payment] = Field(default_factory=list)
    clauses: list[Clause] = Field(default_factory=list)
    evidence: dict[str, dict] = Field(default_factory=dict)
    warnings: list[str] = Field(default_factory=list)

class CalculationResult(BaseModel):
    status: Literal['ok','insufficient_basis']
    reason: str | None = None
    cashflows: list[tuple[date,Decimal]] = Field(default_factory=list)
    nominal_annual: Decimal | None = None
    effective_annual: Decimal | None = None
    legal_rate: Decimal | None = None

class Finding(BaseModel):
    type: Literal['legal_risk','unfavorable','fraud_signal','insufficient_basis']
    trap_code: str | None = None
    clause_id: str | None = None
    original_text: str | None = None
    explanation: str
    action: str | None = None
    legal_basis: list[str] = Field(default_factory=list)

class Report(BaseModel):
    input_hash: str
    conclusion: Literal['safe','consider','high_risk','insufficient_basis','out_of_scope']
    summary: str
    calculation: CalculationResult
    findings: list[Finding]
    coverage: str
    disclaimer: str = 'Công cụ cảnh báo sớm; kết quả không thay thế tư vấn của luật sư hoặc cơ quan có thẩm quyền.'
