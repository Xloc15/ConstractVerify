import pytest

from app.contracts.extraction import Clause
from app.contracts.review import RawReviewObservation
from app.modules.clause_analysis.review import validate_observations
from app.modules.clause_analysis.source_notes import collect


def c(text, id="c1", page=1):
    return Clause(id=id, kind="article", pages=[page], text=text)


@pytest.mark.parametrize("quote", [">", " ", "[…]", "---"])
def test_punctuation_is_not_proof_of_blank_field(quote):
    good, bad = validate_observations(
        [
            RawReviewObservation(
                kind="template_blank", evidence=[{"page": 1, "clause_id": "c1", "quote": quote}]
            )
        ],
        [c(quote)],
    )
    assert not good and bad == 1


def test_blank_field_keeps_label_placeholder_and_source():
    rows = [c("Mục đích vay: […]\nThời hạn khắc phục: [...] ngày.")]
    notes = collect(rows)
    assert any(n.subject == "Mục đích vay" for n in notes)
    assert any(n.detail_code == "blank_cure_term" for n in notes)
    assert all(n.evidence[0].quote in rows[0].text for n in notes)


@pytest.mark.parametrize(
    "borrower,recipient,expected",
    [("B", "B", True), ("B", "A", False), ("X", "X", True), ("X", "Y", False)],
)
def test_recipient_check_uses_defined_role_not_fixed_letter(borrower, recipient, expected):
    rows = [
        c(f"Bên vay:\nTên [...]\nSau đây được gọi là “Bên {borrower}”."),
        c(
            f"[Lựa chọn 2: Nếu vay vật]\nHoàn trả bằng tiền vào tài khoản của Bên {recipient}.",
            "c2",
            2,
        ),
    ]
    notes = collect(rows)
    selected = [n for n in notes if n.detail_code == "recipient_is_borrower"]
    assert bool(selected) == expected
    if selected:
        assert selected[0].applicability[0].quote == "[Lựa chọn 2: Nếu vay vật]"


def test_two_recall_conditions_do_not_merge_and_notice_is_literal():
    rows = [
        c(
            "2.1. Bên cho vay muốn nhận lại tài sản trước hạn phải được Bên B đồng ý.\n"
            "2.2. Yêu cầu Bên B trả lại tài sản trước hạn khi không sử dụng đúng mục đích.\n"
            "2.3. Bên B trả nợ trước hạn phải thông báo bằng văn bản trước 09 ngày."
        )
    ]
    notes = collect(rows)
    assert {n.detail_code for n in notes} >= {
        "recall_consent",
        "recall_purpose",
        "prepayment_notice",
    }
    assert (
        next(n for n in notes if n.detail_code == "prepayment_notice").params["notice_days"] == "09"
    )


def test_negated_consent_does_not_become_required_consent():
    notes = collect([c("Nhận lại tài sản trước hạn không cần Bên B đồng ý.")])
    assert all(n.detail_code != "recall_consent" for n in notes)


def test_ellipsis_in_list_is_not_blank_field():
    assert not collect([c("Các sự kiện như chiến tranh… hoặc thảm họa khác.")])


def test_upfront_mandatory_fee_is_not_a_conditional_cost():
    source = "Phí hồ sơ trừ ngay khi giải ngân, bắt buộc thanh toán và không hoàn lại."
    good, bad = validate_observations(
        [
            RawReviewObservation(
                kind="conditional_cost", evidence=[{"page": 1, "clause_id": "c1", "quote": source}]
            )
        ],
        [c(source)],
    )
    assert not good and bad == 1
