from typing import Literal

from pydantic import BaseModel, ConfigDict

SCHEMA_VERSION = "1.0"
SchemaVersion = Literal["1.0"]


class ContractModel(BaseModel):
    """Lớp gốc cho mọi contract: trường lạ bị báo lỗi ngay (Phan_cong.md §5.1).

    `json_schema_serialization_defaults_required`: trong schema dạng output (OpenAPI → type
    frontend), trường có giá trị mặc định vẫn là required, vì backend luôn trả đủ key.
    """

    model_config = ConfigDict(extra="forbid", json_schema_serialization_defaults_required=True)


class FrozenContractModel(ContractModel):
    """Contract bất biến (Data_Contracts §0.2).

    Danh sách bên trong dùng `tuple` để cả object thật sự không sửa được.
    Muốn đổi thì tạo bản mới: `obj.model_copy(update={...})`.
    """

    model_config = ConfigDict(
        extra="forbid", frozen=True, json_schema_serialization_defaults_required=True
    )
