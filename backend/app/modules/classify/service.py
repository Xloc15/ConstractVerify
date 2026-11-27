"""Cửa vào duy nhất của module `classify` (người làm: Hưng).

Chữ ký hàm: docs/ConstractVerify_Phan_cong.md §3.2. File nội bộ của module do người làm tự quyết.
"""

from app.contracts.classification import Classification, LenderKind
from app.contracts.extraction import ExtractionResult
from app.platform.knowledge.models import KnowledgeBase


def run(
    extraction: ExtractionResult, user_lender_kind: LenderKind, kb: KnowledgeBase
) -> Classification:
    raise NotImplementedError
