"""Small provider transport; public ExtractionResult remains unchanged."""

from typing import Literal

from pydantic import Field, model_validator

from app.contracts.base import ContractModel
from app.contracts.common import DataState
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
    data_state: DataState | None = None
    line_start: int | None = Field(default=None, ge=1)
    line_end: int | None = Field(default=None, ge=1)


class ReadMoney(ContractModel):
    line_start: int | None = Field(default=None, ge=1)
    line_end: int | None = Field(default=None, ge=1)
    data_json: str
    clause: int = Field(ge=1)
    quote: str = Field(min_length=1)
    confidence: float = Field(ge=0, le=1)


class ReadSignal(ContractModel):
    line_start: int | None = Field(default=None, ge=1)
    line_end: int | None = Field(default=None, ge=1)
    code: SignalCode
    clause: int = Field(ge=1)
    quote: str = Field(min_length=1)


class CompactFacts(ContractModel):
    title_text: str | None
    lender_id_number_present: bool
    borrower_id_number_present: bool
    fields: list[ReadField]
    money_items: list[ReadMoney]
    signals: list[ReadSignal]

    @model_validator(mode="before")
    @classmethod
    def _drop_fields_without_evidence(cls, data):
        """Model hay trả trường "không tìm thấy" dạng value_json=null, quote="" thay vì bỏ hẳn.

        Trường không có câu trích thì không có bằng chứng → coi như không ghi (giống khi model
        bỏ trường, đúng chỉ dẫn prompt). `value_json` null kèm câu trích → chuỗi "null" để
        bước chuyển đổi xử lý như mọi giá trị chưa rõ. Chỉ áp cho `fields`: khoản tiền và tín
        hiệu thiếu bằng chứng vẫn bị báo lỗi, không bao giờ bị bỏ im lặng.
        """
        if not isinstance(data, dict) or not isinstance(data.get("fields"), list):
            return data
        kept = []
        for item in data["fields"]:
            if isinstance(item, dict):
                quote = item.get("quote")
                if quote is None or (isinstance(quote, str) and not quote.strip()):
                    continue
                if item.get("value_json") is None:
                    item = {**item, "value_json": "null"}
            kept.append(item)
        return {**data, "fields": kept}


class CompactVision(CompactFacts):
    clauses: list[ReadClause] = Field(min_length=1)
