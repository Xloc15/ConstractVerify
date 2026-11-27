import pytest

from app.modules.extraction.vn_money import parse_daily_rate, parse_money


@pytest.mark.parametrize(
    "text,expected",
    [
        ("10tr", 10_000_000),
        ("1.000.000.000đ", 1_000_000_000),
        ("1,5 triệu", 1_500_000),
        ("mười triệu đồng", 10_000_000),
        ("một tỷ hai trăm ba mươi lăm triệu sáu trăm nghìn đồng", 1_235_600_000),
        ("không đồng", 0),
        ("hai mươi mốt nghìn đồng", 21_000),
    ],
)
def test_money(text, expected):
    assert parse_money(text) == expected


@pytest.mark.parametrize("text", ["1.5 triệu", "1,5đ", "-10tr", "10 USD", "100000000001đ"])
def test_ambiguous_money_rejected(text):
    with pytest.raises(ValueError):
        parse_money(text)


def test_daily_rate():
    assert parse_daily_rate("2.000đ/triệu/ngày") == {
        "kind": "amount_per_unit",
        "amount": 2000,
        "per_principal": 1000000,
        "period": "day",
    }
