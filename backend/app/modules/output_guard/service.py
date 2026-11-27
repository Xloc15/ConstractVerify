"""Cửa vào duy nhất của module `output_guard` (người làm: Lộc).

Chữ ký hàm: docs/ConstractVerify_Phan_cong.md §3.2. File nội bộ của module do người làm tự quyết.
"""

from app.contracts.calc import CalculationResult
from app.contracts.loan import ConfirmedLoanInfo
from app.contracts.report import Report, ReportDraft
from app.platform.knowledge.models import KnowledgeBase


def run(
    draft: ReportDraft, calc: CalculationResult, confirmed: ConfirmedLoanInfo, kb: KnowledgeBase
) -> Report:
    raise NotImplementedError
