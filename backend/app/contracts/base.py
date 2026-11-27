from pydantic import BaseModel, ConfigDict


class ContractModel(BaseModel):
    """Lớp gốc cho mọi contract: trường lạ bị báo lỗi ngay (Phan_cong.md §5.1)."""

    model_config = ConfigDict(extra="forbid", json_schema_serialization_defaults_required=True)
