import json
from types import SimpleNamespace

import pytest

from app.modules.extraction import service
from app.modules.extraction.adapter import convert
from app.modules.extraction.compact_schema import CompactFacts, CompactVision
from app.modules.extraction.recovery import recover_fields


@pytest.fixture(autouse=True)
def _always_repair(monkeypatch):
    """Các test này kiểm tra đường lượt 2 (nhờ AI sửa): tắt việc nhận ngay ở lượt 1."""
    monkeypatch.setattr(service, "FIRST_PASS_MAX_ISSUES", -1)


def pages(tmp_path, count):
    return SimpleNamespace(
        total_pages=count,
        pages=[
            SimpleNamespace(page_no=i + 1, image_path=str(tmp_path / f"{i}.jpg"))
            for i in range(count)
        ],
    )


def payload(quote, value, path="fields.interest"):
    return CompactVision(
        title_text=None,
        lender_id_number_present=False,
        borrower_id_number_present=False,
        clauses=[dict(page=1, kind="article", text=quote)],
        money_items=[],
        signals=[],
        fields=[
            dict(
                path=path,
                value_json=json.dumps(value),
                status="found",
                data_state="extracted",
                clause=1,
                quote=quote,
            )
        ],
    )


def interest(**kwargs):
    return dict(kind="rate", rate="0.2", method="unknown", base="principal_stated", **kwargs)


@pytest.mark.parametrize(
    "unit,expected", [("năm", "year"), ("tháng", "month"), ("ngày", "day"), ("tuần", "week")]
)
def test_literal_rate_unit_without_calculating_or_changing_rate(unit, expected):
    result = convert(payload(f"Lãi suất 20%/{unit}", interest()))
    assert result.fields.interest.value.period == expected
    assert str(result.fields.interest.value.rate) == "0.2"


@pytest.mark.parametrize(
    "quote,value",
    [
        ("Lãi 20%", interest()),
        ("Lãi 10%/năm", interest()),
        ("Lãi 20%/tháng", interest(period="year")),
        ("Lãi 20%/năm hoặc 20%/tháng tùy lựa chọn", interest()),
    ],
)
def test_no_guessed_period_or_silent_period_conflict(quote, value):
    raw, issues = recover_fields(payload(quote, value))
    assert raw.fields.interest.value is None
    assert raw.fields.interest.data_state == "partial"
    assert raw.fields.interest.evidence.quote == quote
    assert issues


@pytest.mark.parametrize(
    "path", ["fields.interest", "fields.late_interest", "fields.breach_penalty"]
)
def test_multiplier_is_never_an_absolute_rate(path):
    val = (
        {**interest(period="year"), "rate": "1.5"}
        if path.endswith(".interest")
        else dict(kind="rate", rate="1.5", base="principal_stated")
    )
    raw, issues = recover_fields(
        payload("Lãi quá hạn bằng 150% mức lãi suất thỏa thuận.", val, path)
    )
    assert getattr(raw.fields, path.split(".")[-1]).value is None
    assert issues[0].issue_codes == ["relative_rate_requires_review"]


def test_percent_of_principal_is_not_a_rate_multiplier():
    raw = convert(
        payload(
            "Phạt 5% của dư nợ gốc.",
            dict(kind="rate", rate="0.05", base="outstanding"),
            "fields.breach_penalty",
        )
    )
    assert str(raw.fields.breach_penalty.value.rate) == "0.05"


def test_duplicate_field_never_chooses_first_or_last_value():
    data = payload("Gốc 1000 đồng; phụ lục ghi 2000 đồng.", 1000, "fields.principal_stated")
    data.fields.append(data.fields[0].model_copy(update={"value_json": "2000"}))
    raw, issues = recover_fields(data)
    assert raw.fields.principal_stated.value is None
    assert raw.fields.principal_stated.data_state == "conflicting"
    assert issues[0].issue_codes == ["duplicate_field"]


def test_invalid_money_keeps_grounded_pending_issue_and_never_becomes_zero():
    data = payload("Lãi 20%, phí hồ sơ 200 đồng.", interest())
    from app.modules.extraction.compact_schema import ReadMoney

    data.money_items = [
        ReadMoney(data_json="{}", clause=1, quote="phí hồ sơ 200 đồng", confidence=1)
    ]
    raw, issues = recover_fields(data)
    assert raw.money_items == []
    assert issues[0].field == "money_items.0"
    assert issues[0].evidence.quote == "phí hồ sơ 200 đồng"
    data.money_items[0].quote = "invented quote"
    with pytest.raises(ValueError):
        recover_fields(data)


def test_invalid_evidence_never_becomes_a_field_fact():
    data = payload("Không ghi tiền vay.", 1000, "fields.principal_stated")
    data.fields[0].clause = 999
    raw, issues = recover_fields(data)
    assert raw.fields.principal_stated.value is None
    assert raw.fields.principal_stated.evidence is None
    assert issues[0].issue_codes == ["clause_reference"]


def test_second_attempt_preserves_good_fields_and_all_pages(tmp_path, kb, monkeypatch):
    data = payload("Gốc 1000 đồng. Lãi trả theo thỏa thuận.", interest())
    good = data.fields[0].model_copy(
        update={"path": "fields.principal_stated", "value_json": "1000"}
    )
    data.fields.append(good)
    data.clauses.append(
        data.clauses[0].model_copy(
            update={"page": 2, "text": "Bên vay trả trước hạn theo thỏa thuận."}
        )
    )
    monkeypatch.setattr(service, "read_vision_pages", lambda _, *args, **kwargs: (data.clauses, {}))

    class Client:
        vision_pages_extraction = True
        model = "test"
        calls = 0

        def complete(self, **kw):
            self.calls += 1
            return CompactFacts.model_validate(data.model_dump(exclude={"clauses"}))

    client = Client()
    result = service.run(pages(tmp_path, 2), client, kb)
    assert client.calls == 2
    assert result.fields.principal_stated.value == 1000
    assert result.fields.interest.value is None
    assert result.fields.interest.evidence.quote in result.clauses[0].text
    assert [c.pages for c in result.clauses] == [[1], [2]]
    assert result.recovery_issues[0].field == "fields.interest"
    assert result.missing


def test_independent_interest_survives_multiplier_elsewhere_in_evidence():
    raw = convert(payload("Lãi suất 20%/năm. Lãi quá hạn bằng 150% mức lãi suất này.", interest()))
    assert str(raw.fields.interest.value.rate) == "0.2"
    assert raw.fields.interest.value.period == "year"


def client_for(data, second_error=None):
    class Client:
        vision_pages_extraction = True
        model = "test"
        calls = 0

        def complete(self, **kw):
            self.calls += 1
            if self.calls == 2 and second_error:
                raise second_error
            return CompactFacts.model_validate(data.model_dump(exclude={"clauses"}))

    return Client()


def test_grounded_bad_fee_becomes_mandatory_pending_user_decision(tmp_path, kb, monkeypatch):
    from app.contracts.loan import ConfirmEdits
    from app.modules.confirm.review import build
    from app.modules.extraction.compact_schema import ReadMoney

    data = payload("Phí tính theo thỏa thuận riêng.", None, "fields.principal_stated")
    data.fields = []
    data.money_items = [
        ReadMoney(data_json="{}", clause=1, quote=data.clauses[0].text, confidence=1)
    ]
    monkeypatch.setattr(service, "read_vision_pages", lambda _, *args, **kwargs: (data.clauses, {}))
    result = service.run(pages(tmp_path, 1), client_for(data), kb)
    assert not result.money_items
    assert len(result.unaccounted_amounts) == 1
    unknown = result.unaccounted_amounts[0]
    assert unknown.amount is None
    assert unknown.context == data.clauses[0].text
    view = build(result, ConfirmEdits(extraction_id=result.extraction_id), None, {})
    assert f"unaccounted_amounts[{unknown.id}]" in view.pending


def test_rejected_scope_signal_cannot_authorize_civil_rate_cap(tmp_path, kb, monkeypatch):
    from app.modules.classify.service import run as classify
    from app.modules.extraction.compact_schema import ReadSignal

    data = payload("Hợp đồng vay tiền.", "loan", "document.kind")
    data.signals = [ReadSignal(code="credit_institution_name", clause=1, quote="unverified bank")]
    monkeypatch.setattr(service, "read_vision_pages", lambda _, *args, **kwargs: (data.clauses, {}))
    result = service.run(pages(tmp_path, 1), client_for(data), kb)
    assert not result.contract_type_signals
    assert any(i.field.startswith("contract_type_signals.") for i in result.recovery_issues)
    classification = classify(result, "individual", kb)
    assert classification.scope == "needs_verification"
    assert classification.lender_kind == "unknown"


def test_repair_503_retains_prior_validated_fields_with_explicit_warning(tmp_path, kb, monkeypatch):
    from app.contracts.errors import AppError

    data = payload("Lãi trả theo thỏa thuận.", interest())
    monkeypatch.setattr(service, "read_vision_pages", lambda _, *args, **kwargs: (data.clauses, {}))
    client = client_for(data, AppError("VISION_API_ERROR", "Unavailable", {"http_status": 503}))
    result = service.run(pages(tmp_path, 1), client, kb)
    assert client.calls == 2
    assert result.fields.interest.value is None
    assert result.fields.interest.evidence.quote == data.clauses[0].text
    assert any("repair_provider_unavailable" in i.issue_codes for i in result.recovery_issues)


@pytest.mark.parametrize(
    "code,status",
    [("VISION_API_ERROR", 401), ("VISION_CONTENT_BLOCKED", 403), ("VISION_RATE_LIMIT", 429)],
)
def test_auth_quota_and_content_errors_are_not_masked(tmp_path, kb, monkeypatch, code, status):
    from app.contracts.errors import AppError

    data = payload("Lãi trả theo thỏa thuận.", interest())
    monkeypatch.setattr(service, "read_vision_pages", lambda _, *args, **kwargs: (data.clauses, {}))
    client = client_for(data, AppError(code, "Stop", {"http_status": status}))
    with pytest.raises(AppError, match=code):
        service.run(pages(tmp_path, 1), client, kb)


def test_invalid_currency_requires_scope_review_even_with_user_lender_choice(kb, extracted):
    from app.contracts.extraction import ExtractionRecovery
    from app.modules.classify.service import run as classify

    extracted.recovery_issues = [
        ExtractionRecovery(field="document.currency", issue_codes=["value_error"])
    ]
    classification = classify(extracted, "individual", kb)
    assert classification.scope == "needs_verification"
