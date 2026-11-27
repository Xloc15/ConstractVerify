"""Cửa vào duy nhất của module `aggregate` (người làm: Lộc).

Chữ ký hàm: docs/ConstractVerify_Phan_cong.md §3.2. File nội bộ của module do người làm tự quyết.
"""

from app.contracts.calc import CalculationResult
from app.contracts.classification import Classification
from app.contracts.extraction import ExtractionResult
from app.contracts.finding import Finding
from app.contracts.report import AggregatedResult
from app.platform.knowledge.models import KnowledgeBase


def run(
    rule_findings: list[Finding],
    clause_findings: list[Finding] | None,
    calc: CalculationResult,
    classification: Classification,
    extraction: ExtractionResult,
    kb: KnowledgeBase,
) -> AggregatedResult:
    raise NotImplementedError
