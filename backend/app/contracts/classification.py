"""Module classify: Classification (Data_Contracts §5).

Bảng quyết định nằm trong code của module `classify`, không nằm ở đây.
"""

from pydantic import model_validator

from app.contracts.base import SCHEMA_VERSION, FrozenContractModel, SchemaVersion
from app.contracts.enums import DocumentKind, LenderKind, RuleSet, Scope

__all__ = ["Classification", "LenderKind"]  # LenderKind giữ import cũ: classify/service.py


class Classification(FrozenContractModel):
    schema_version: SchemaVersion = SCHEMA_VERSION
    document_kind: DocumentKind
    lender_kind_user: LenderKind
    """Người dùng chọn ở màn Quét (hoặc đổi ở màn Xác nhận)."""
    lender_kind: LenderKind
    """Kết luận cuối. Dùng để lọc `applies_to` của mã bẫy."""
    scope: Scope
    rule_set: RuleSet | None
    """Trường DUY NHẤT để chọn bộ quy tắc và lọc đoạn luật. null khi out_of_scope."""
    conflict: bool
    reason_explanations: tuple[str, ...] = ()
    """Code-owned display text from the selected classification reason templates."""
    reason_codes: tuple[str, ...]
    input_hash: str
    """hash(extraction_id, lender_kind_user)."""

    @model_validator(mode="after")
    def _rule_set_matches_scope(self) -> "Classification":
        if (self.scope is Scope.OUT_OF_SCOPE) != (self.rule_set is None):
            raise ValueError("rule_set phải null khi và chỉ khi scope=out_of_scope")
        return self
