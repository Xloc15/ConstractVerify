"""Cửa vào duy nhất của module `rule_engine` (người làm: Lộc).

Chữ ký hàm: docs/ConstractVerify_Phan_cong.md §3.2. File nội bộ của module do người làm tự quyết.
"""

from app.contracts.calc import CalculationResult
from app.contracts.classification import Classification
from app.contracts.finding import Finding
from app.contracts.loan import ConfirmedLoanInfo
from app.platform.knowledge.models import KnowledgeBase


def run(
    confirmed: ConfirmedLoanInfo, classification: Classification, kb: KnowledgeBase
) -> tuple[CalculationResult, list[Finding]]:
    raise NotImplementedError
