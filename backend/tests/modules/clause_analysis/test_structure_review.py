from app.contracts.extraction import Clause
from app.contracts.review import ReviewObservation
from app.contracts.source_text import has_placeholder
from app.modules.clause_analysis.source_notes import collect, merge_notes


def c(text, id="c1", page=1):
    return Clause(id=id, kind="article", pages=[page], text=text)


def test_calendar_dates_are_not_durations_and_multi_fields_split():
    notes = collect(
        [c("Hợp đồng ký ngày …tháng…năm…\nCMND/CCCD số: [...] Ngày cấp: [...] Nơi cấp: [...]")]
    )
    assert {n.subject for n in notes} >= {"Ngày ký hợp đồng", "Ngày cấp", "Nơi cấp", "CMND/CCCD số"}
    assert next(n for n in notes if n.subject == "Ngày cấp").detail_code == "blank_id_date"
    assert (
        next(n for n in notes if n.subject == "Ngày ký hợp đồng").detail_code
        == "blank_signing_date"
    )
    assert all(n.detail_code not in {"blank_cure_term", "blank_loan_term"} for n in notes)


def test_prose_and_options_ellipsis_not_placeholder():
    for text in ["chiến tranh... hoặc các thảm họa khác…", "[Lựa chọn 2: Vật (vàng, kim quý,...)]"]:
        assert not has_placeholder(text)
        assert not collect([c(text)])
    assert has_placeholder("Lãi suất: […] %/năm")
    assert has_placeholder("Ký ngày …tháng…năm…")


def test_party_options_across_pages_and_reset_at_article():
    notes = collect(
        [
            c(
                "Bên Cho Vay:\n"
                "[Lựa chọn 1: Nếu là cá nhân]\n"
                "Ông (bà): [...]\n"
                "[Lựa chọn 2: Nếu là tổ chức]\n"
                "Tên đăng ký: [...]"
            ),
            c(
                "Trụ sở chính: [...]\n"
                "Sau đây được gọi là “Bên A”.\n"
                "Bên Đi Vay:\n"
                "[Lựa chọn 1: Nếu là cá nhân]\n"
                "Ông (bà): [...]",
                "c2",
                2,
            ),
            c(
                "[Lựa chọn 2: Nếu là tổ chức]\n"
                "Tên đăng ký: [...]\n"
                "Điều 1. Khoản vay\n"
                "Lãi suất: [...] %/năm",
                "c3",
                3,
            ),
        ]
    )
    names = [n for n in notes if n.subject == "Tên đăng ký"]
    assert len(names) == 2 and {n.owner for n in names} == {"lender", "borrower"}
    assert all("tổ chức" in n.applicability[0].quote for n in names)
    address = next(n for n in notes if n.subject == "Trụ sở chính")
    assert address.owner == "lender" and address.applicability[0].page == 1
    rate = next(n for n in notes if "Lãi suất" in n.subject)
    assert not rate.applicability and rate.owner is None


def test_model_short_quote_expands_and_deduplicates_only_same_provision():
    text = (
        "4.1.4. Bên A nhận lại tài sản trước hạn phải được Bên B đồng ý.\n"
        "4.1.5. Yêu cầu Bên B trả lại tài sản trước hạn do dùng sai mục đích.\n"
        "5.1.3. Trả nợ trước hạn phải thông báo cho Bên A bằng\n"
        "văn bản trước 05 ngày. Trả lãi đến thời điểm trả."
    )
    model = [
        ReviewObservation(
            kind="recall_condition",
            evidence=[{"page": 1, "clause_id": "c1", "quote": "Bên A nhận lại tài sản trước hạn"}],
        ),
        ReviewObservation(
            kind="prepayment_rule",
            evidence=[
                {
                    "page": 1,
                    "clause_id": "c1",
                    "quote": "Trả nợ trước hạn phải thông báo cho Bên A bằng",
                }
            ],
        ),
    ]
    notes = merge_notes(model, [c(text)])
    assert len([n for n in notes if n.kind == "recall_condition"]) == 2
    pre = [n for n in notes if n.kind == "prepayment_rule"]
    assert len(pre) == 1 and "văn bản trước 05 ngày" in pre[0].evidence[0].quote


def test_term_retains_existing_start_without_guessing_unit():
    notes = collect([c("Thời hạn vay: [...] kể từ ngày bên vay nhận tài sản.")])
    assert notes[0].detail_code == "blank_loan_term"
    assert "kể từ ngày" in notes[0].evidence[0].quote


def test_asset_value_at_signing_and_relative_transfer_are_not_signing_date():
    notes = collect(
        [
            c(
                "Giá trị tài sản tại thời điểm ký Hợp đồng: […]\n"
                "Bàn giao trong vòng […] ngày kể từ ngày hai bên ký Hợp đồng."
            )
        ]
    )
    assert all(n.detail_code != "blank_signing_date" for n in notes)
    assert notes[0].detail_code == "blank_field"
