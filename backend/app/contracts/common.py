"""Kiểu dữ liệu và khối dùng chung (Data_Contracts §0.1, §0.3, §2)."""

import hashlib
import json
from datetime import date
from decimal import Decimal
from typing import Annotated, Any, Literal

from pydantic import (
    BaseModel,
    BeforeValidator,
    Field,
    PlainSerializer,
    Strict,
    WithJsonSchema,
    model_validator,
)

from app.contracts.base import ContractModel, FrozenContractModel
from app.contracts.enums import FieldStatus, ValueSource

# ── §0.1 Kiểu dữ liệu ──

Money = Annotated[int, Strict(), Field(ge=0)]
"""Tiền, số nguyên đồng, luôn ≥ 0. `Strict` để không nhận float hay chuỗi."""

SignedMoney = Annotated[int, Strict()]
"""Tiền có dấu. Chỉ dùng cho `CashFlow.amount` (giải ngân âm, bên vay trả dương)."""


def _reject_float(v: Any) -> Any:
    if isinstance(v, bool | float):
        raise ValueError('Rate phải là chuỗi decimal (vd "0.2") hoặc Decimal, không dùng float')
    return v


def _format_decimal(d: Decimal) -> str:
    """Dạng chuỗi ổn định: "0.20" và "0.2" đều ra "0.2"; không bao giờ ra "2E-1"."""
    return format(d.normalize(), "f")


Rate = Annotated[
    Decimal,
    BeforeValidator(_reject_float),
    Field(ge=0, allow_inf_nan=False),
    PlainSerializer(_format_decimal, return_type=str, when_used="json"),
    WithJsonSchema({"type": "string", "pattern": r"^\d+(\.\d+)?$", "examples": ["0.2"]}),
]
"""Tỷ lệ (`0.2` = 20%). JSON luôn là chuỗi, để không đi qua float."""

Date = date
"""Ngày `YYYY-MM-DD`, không có giờ."""

Confidence = Annotated[float, Field(ge=0, le=1)]
"""Mức tự tin LLM tự báo. CHỈ để tô màu UI, không dùng để tính hay kết luận."""

Path = str
"""Đường dẫn trường (§0.3): `fields.amount_received`, `money_items[m1]`,
`unaccounted_amounts[u1]`."""


# ── §2.1 Evidence ──


class BBox(FrozenContractModel):
    """Khung trên ảnh, tỷ lệ 0–1. MVP luôn null."""

    x: Annotated[float, Field(ge=0, le=1)]
    y: Annotated[float, Field(ge=0, le=1)]
    w: Annotated[float, Field(ge=0, le=1)]
    h: Annotated[float, Field(ge=0, le=1)]


class Evidence(FrozenContractModel):
    page: Annotated[int, Field(ge=1)]
    clause_id: str
    quote: str | None = None
    """Phải là chuỗi con của `Clause.text` (kiểm ở aggregate, không kiểm ở đây)."""
    bbox: BBox | None = None


# ── §2.2 FieldValue[T] ──


DataState = Literal[
    "extracted", "blank", "not_found", "partial", "unreadable", "conflicting", "not_applicable"
]


class FieldValue[T](ContractModel):
    """Một trường do LLM đọc. Luôn có đủ 5 key (không có giá trị mặc định)."""

    value: T | None
    status: FieldStatus
    raw_text: str | None
    confidence: Confidence | None
    evidence: Evidence | None
    data_state: DataState | None = None
    """Detailed read state; old status remains compatible with calculation gates."""

    @model_validator(mode="after")
    def _check_status(self) -> "FieldValue[T]":
        s = self.status
        if (
            self.data_state in {"blank", "not_found", "not_applicable", "unreadable", "conflicting"}
            and self.value is not None
        ):
            raise ValueError("Unknown/non-applicable/conflicting fields must remain null")
        if self.data_state == "extracted" and s is not FieldStatus.FOUND:
            raise ValueError("extracted requires found")
        if (
            self.data_state in {"blank", "partial", "conflicting", "not_applicable"}
            and self.evidence is None
        ):
            raise ValueError("Detailed state requires supporting evidence")
        if s is FieldStatus.FOUND:
            missing = [k for k in ("value", "raw_text", "evidence") if getattr(self, k) is None]
            if missing:
                raise ValueError(f"status=found cần có {missing}")
        elif s is FieldStatus.NOT_STATED:
            filled = [k for k in ("value", "raw_text", "evidence") if getattr(self, k) is not None]
            if filled:
                raise ValueError(f"status=not_stated thì {filled} phải null")
        elif s is FieldStatus.UNREADABLE:
            if self.value is not None:
                raise ValueError("status=unreadable thì value phải null")
            if self.evidence is None:
                raise ValueError("status=unreadable cần evidence (chỉ chỗ không đọc được)")
        elif s is FieldStatus.AMBIGUOUS:
            if self.raw_text is None or self.evidence is None:
                raise ValueError("status=ambiguous cần raw_text và evidence")
        return self


# ── §2.3 ConfirmedValue[T] ──


class ConfirmedValue[T](FrozenContractModel):
    value: T | None
    source: ValueSource
    original_status: FieldStatus
    """Trạng thái lúc trích xuất: nhờ đó bước sau biết hợp đồng CÓ GHI trường này hay không."""
    confirmed: bool

    @model_validator(mode="after")
    def _derived_must_be_confirmed(self) -> "ConfirmedValue[T]":
        if self.source is ValueSource.DERIVED and not self.confirmed:
            raise ValueError("source=derived thì bắt buộc confirmed=true (invariant I3)")
        return self


# ── Hash chuẩn hóa (dùng cho ConfirmedLoanInfo.hash, Classification.input_hash…) ──


def canonical_hash(obj: BaseModel | dict[str, Any], exclude: set[str] | None = None) -> str:
    """sha256 của JSON chuẩn hóa: sắp key, Decimal dạng chuỗi, không khoảng trắng thừa.

    Trả về dạng `"sha256:<hex>"`. `exclude` là các key cấp cao nhất không tính vào hash
    (ví dụ `{"version", "hash"}` cho ConfirmedLoanInfo, Data_Contracts §7).
    """
    if isinstance(obj, BaseModel):
        data = obj.model_dump(mode="json", exclude=exclude)
    else:
        data = {k: v for k, v in obj.items() if k not in (exclude or set())}
    payload = json.dumps(data, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return "sha256:" + hashlib.sha256(payload.encode("utf-8")).hexdigest()
