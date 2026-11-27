"""Cửa vào duy nhất của module `extraction` (người làm: Hưng).

Chữ ký hàm: docs/ConstractVerify_Phan_cong.md §3.2. File nội bộ của module do người làm tự quyết.
"""

from app.contracts.extraction import ExtractionResult
from app.contracts.ingest import PageSet
from app.platform.knowledge.models import KnowledgeBase
from app.platform.llm.client import LLMClient


def run(pages: PageSet, llm: LLMClient, kb: KnowledgeBase) -> ExtractionResult:
    raise NotImplementedError
