import pytest
from pydantic import ValidationError

from app.contracts.common import ConfirmedValue, FieldValue, Money
from app.contracts.loan import ConfirmEdits

# Mỗi test truyền đủ trường bắt buộc, để lỗi đến từ đúng quy tắc đang kiểm
# (contract main không có giá trị mặc định cho FieldValue/ConfirmedValue).


def test_status_cannot_claim_found_without_evidence():
    with pytest.raises(ValidationError, match="status=found"):
        FieldValue[Money](
            value=100, status="found", raw_text="100đ", confidence=None, evidence=None
        )


def test_derived_value_cannot_self_confirm():
    with pytest.raises(ValidationError, match="I3"):
        ConfirmedValue[Money](
            value=100, source="derived", original_status="not_stated", confirmed=False
        )


def test_unknown_fields_forbidden():
    with pytest.raises(ValidationError, match="extra_forbidden|Extra inputs"):
        ConfirmEdits(extraction_id="test", verified=True)


@pytest.mark.parametrize("value", [10.0, True, -1])
def test_money_is_strict_nonnegative_integer(value):
    with pytest.raises(ValidationError):
        ConfirmedValue[Money](
            value=value, source="extracted", original_status="found", confirmed=True
        )
    ConfirmedValue[Money](value=0, source="extracted", original_status="found", confirmed=True)
