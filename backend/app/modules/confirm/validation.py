from pydantic import TypeAdapter, ValidationError

from app.contracts.errors import AppError
from app.contracts.extraction import Fields


def checked_overrides(overrides: dict):
    result = {}
    for path, value in overrides.items():
        name = path.removeprefix("fields.")
        if path != f"fields.{name}" or name not in Fields.model_fields:
            raise AppError(
                "CONFIRM_FIELD_INVALID", "Trường chỉnh sửa không hợp lệ.", {"field": path}
            )
        annotation = Fields.model_fields[name].annotation.model_fields["value"].annotation
        try:
            result[name] = TypeAdapter(annotation).validate_python(value)
        except ValidationError:
            raise AppError(
                "CONFIRM_FIELD_INVALID", "Giá trị chỉnh sửa không hợp lệ.", {"field": path}
            ) from None
    return result
