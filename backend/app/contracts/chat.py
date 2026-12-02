"""Chatbot theo từng hợp đồng (ADR 0004).

Mỗi cuộc trò chuyện gắn với đúng một phiên/hợp đồng. Câu trả lời chỉ dựa trên báo cáo, số liệu
đã xác nhận, điều khoản (đã che PII), căn cứ báo cáo đã dùng và glossary; nguồn và con số được
code kiểm trước khi trả về.
"""

from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.contracts.base import ContractModel


class ChatRequest(ContractModel):
    message: Annotated[str, Field(min_length=1, max_length=1000)]


class ChatCitation(ContractModel):
    """Nguồn của câu trả lời; giao diện mở được câu gốc/căn cứ từ đây."""

    kind: Literal["clause", "legal", "glossary"]
    ref: str
    """clause_id | chunk_id | khóa glossary"""
    label: str
    """"Điều khoản trang 2", "BLDS 2015, Điều 468, khoản 1", tên thuật ngữ."""
    text: str
    """Câu gốc (đã che PII) / nội dung đoạn luật / định nghĩa thuật ngữ."""
    page: int | None = None
    url: str | None = None


ChatOutcome = Literal["answered", "out_of_scope", "guarded"]
"""answered: qua kiểm tra · out_of_scope: từ chối theo mẫu · guarded: câu của model không qua
kiểm tra (nguồn/số lạ), đã thay bằng câu an toàn."""


class ChatTurn(ContractModel):
    role: Literal["user", "assistant"]
    content: str
    citations: list[ChatCitation] = []
    outcome: ChatOutcome | None = None
    created_at: datetime


class ChatAnswer(ContractModel):
    answer: str
    citations: list[ChatCitation] = []
    outcome: ChatOutcome
    questions_left: int
    """Số câu hỏi còn lại trong phiên."""
    report_input_hash: str
    """Báo cáo mà câu trả lời dựa vào (= Report.input_hash)."""


class ChatHistory(ContractModel):
    session_id: str
    turns: list[ChatTurn] = []
    questions_left: int


class ChatRawAnswer(BaseModel):
    """Structured output của LLM chat. Chỉ dùng trong module chat."""

    model_config = ConfigDict(extra="forbid")
    answer: str
    clause_ids: list[str] = Field(default_factory=list)
    chunk_ids: list[str] = Field(default_factory=list)
    glossary_keys: list[str] = Field(default_factory=list)
    out_of_scope: bool = False
