"""Cửa vào duy nhất của module `clause_analysis` (người làm: Lộc).

Chữ ký hàm: docs/ConstractVerify_Phan_cong.md §3.2. File nội bộ của module do người làm tự quyết.
"""

from app.contracts.classification import Classification
from app.contracts.extraction import Clause
from app.contracts.finding import Finding
from app.platform.knowledge.models import KnowledgeBase
from app.platform.llm.client import LLMClient


def run(
    clauses: list[Clause], classification: Classification, llm: LLMClient, kb: KnowledgeBase
) -> list[Finding]:
    raise NotImplementedError
