"""Cửa vào duy nhất của module `explain` (người làm: Lộc).

Chữ ký hàm: docs/ConstractVerify_Phan_cong.md §3.2. File nội bộ của module do người làm tự quyết.
"""

from app.contracts.calc import CalculationResult
from app.contracts.report import AggregatedResult, ReportDraft
from app.platform.knowledge.models import KnowledgeBase
from app.platform.llm.client import LLMClient


def run(
    aggregated: AggregatedResult,
    calc: CalculationResult,
    kb: KnowledgeBase,
    llm: LLMClient | None,
) -> ReportDraft:
    raise NotImplementedError
