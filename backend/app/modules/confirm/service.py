"""Cửa vào duy nhất của module `confirm` (người làm: Hưng).

Chữ ký hàm: docs/ConstractVerify_Phan_cong.md §3.2. File nội bộ của module do người làm tự quyết.
"""

from app.contracts.classification import Classification
from app.contracts.extraction import ExtractionResult
from app.contracts.loan import ConfirmEdits, ConfirmedLoanInfo


def run(
    extraction: ExtractionResult,
    classification: Classification,
    edits: ConfirmEdits,
    previous: ConfirmedLoanInfo | None,
) -> ConfirmedLoanInfo:
    raise NotImplementedError
