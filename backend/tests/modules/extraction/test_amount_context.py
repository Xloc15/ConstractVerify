import pytest

from app.modules.extraction.coverage import amount_context


@pytest.mark.parametrize("sentence,amount", [
    ("Phí hồ sơ, phí dịch vụ, bảo hiểm bắt buộc, tiền cọc và các khoản phí khác liên quan khoản vay: đều bằng 0 đồng; không có khoản thu riêng.", "0 đồng"),
    ("Lãi suất 12%/năm, lãi đơn trên gốc 100.000.000 đồng; không nhập lãi vào gốc.", "100.000.000 đồng"),
    ("Trả 12.500,50 đồng vào ngày 02/12/2026.", "12.500,50 đồng"),
    ("Phí dịch vụ bằng 0 đồng, không phải thanh toán", "0 đồng"),
])
def test_amount_context_preserves_complete_sentence(sentence, amount):
    text = "Điều khoản trước.\n" + sentence + "\nĐiều khoản sau."
    start = text.index(amount)
    snippet = amount_context(text, start, start + len(amount))
    assert snippet == sentence
    assert snippet in text


def test_amount_context_at_document_edges_and_multiple_amounts():
    text = "Nhận 8 triệu đồng và trả 10 triệu đồng"
    for amount in ("8 triệu đồng", "10 triệu đồng"):
        start = text.index(amount)
        assert amount_context(text, start, start + len(amount)) == text
