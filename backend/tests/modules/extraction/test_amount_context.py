import pytest

from app.modules.extraction.coverage import MAX_CONTEXT, amount_context, sentence_bounds


@pytest.mark.parametrize(
    "sentence,amount",
    [
        (
            "Phí hồ sơ, phí dịch vụ, bảo hiểm bắt buộc, tiền cọc và các khoản phí khác liên quan "
            "khoản vay: đều bằng 0 đồng; không có khoản thu riêng.",
            "0 đồng",
        ),
        (
            "Lãi suất 12%/năm, lãi đơn trên gốc 100.000.000 đồng; không nhập lãi vào gốc.",
            "100.000.000 đồng",
        ),
        ("Trả 12.500,50 đồng vào ngày 02/12/2026.", "12.500,50 đồng"),
        ("Phí dịch vụ bằng 0 đồng, không phải thanh toán", "0 đồng"),
    ],
)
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


def _context(text, amount):
    start = text.index(amount)
    return amount_context(text, start, start + len(amount))


def test_wrapped_lines_are_joined_into_one_sentence():
    text = "Bên A cho Bên B vay số tiền\n50.000.000 đồng để mua xe\nvà phải hoàn trả đúng hạn."
    assert _context(text, "50.000.000 đồng") == (
        "Bên A cho Bên B vay số tiền 50.000.000 đồng để mua xe và phải hoàn trả đúng hạn."
    )


@pytest.mark.parametrize(
    "text,expected_start",
    [
        ("Phí công chứng tại TP. Hồ Chí Minh là 500.000 đồng.", "Phí công chứng"),
        ("Ông Nguyễn V. An nhận 500.000 đồng.", "Ông Nguyễn"),
        ("Các khoản phí, lệ phí v.v. bằng 500.000 đồng.", "Các khoản phí"),
    ],
)
def test_abbreviations_do_not_end_the_sentence(text, expected_start):
    assert _context(text, "500.000 đồng").startswith(expected_start)


def test_numbered_items_and_new_articles_are_boundaries():
    text = "Điều 5. Phí\n1. Phí hồ sơ 500.000 đồng thu khi ký.\n2. Phí khác 0 đồng."
    assert _context(text, "500.000 đồng") == "1. Phí hồ sơ 500.000 đồng thu khi ký."


def test_very_long_sentence_keeps_a_bounded_window_around_the_amount():
    rows = " ".join(f"mục {i} giá {i}00.000 đồng" for i in range(1, 120))
    text = "Bảng phí: " + rows
    context = _context(text, "5900.000 đồng")
    assert "5900.000 đồng" in context
    assert len(context) <= MAX_CONTEXT + 2 and context.startswith("…") and context.endswith("…")


def test_bounds_can_be_shared_across_amounts_of_one_clause():
    text = "Nhận 8 triệu đồng. Trả 10 triệu đồng."
    bounds = sentence_bounds(text)
    start = text.index("10 triệu đồng")
    assert amount_context(text, start, start + 13, bounds) == "Trả 10 triệu đồng."
