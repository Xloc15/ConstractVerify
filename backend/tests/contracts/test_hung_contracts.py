import pytest
from pydantic import ValidationError

from app.contracts.common import ConfirmedValue, FieldValue, Money
from app.contracts.loan import ConfirmEdits


def test_status_cannot_claim_found_without_evidence():
    with pytest.raises(ValidationError):
        FieldValue[Money](value=100, status="found")


def test_derived_value_cannot_self_confirm():
    with pytest.raises(ValidationError):
        ConfirmedValue[Money](value=100, source="derived", confirmed=False)


def test_unknown_fields_forbidden():
    with pytest.raises(ValidationError):
        ConfirmEdits(extraction_id="test", verified=True)


@pytest.mark.parametrize("value", [10.0, True, -1])
def test_money_is_strict_nonnegative_integer(value):
    with pytest.raises(ValidationError):
        ConfirmedValue[Money](value=value)
