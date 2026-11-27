import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.contracts.errors import AppError
from app.modules.extraction.coverage import find_unaccounted
from app.modules.extraction.pii import redact
from app.modules.extraction.postprocess import process
from app.modules.extraction.raw_schema import VisionExtraction
from app.modules.extraction.service import run


def raw_case():
    path = Path(__file__).parents[2] / "fixtures/cases/case01_clean/vision.json"
    return json.loads(path.read_text(encoding="utf-8"))


def test_extraction_keeps_shape_and_code_owned_metadata(kb):
    class Client:
        model = "fake-vision"

        def complete(self, **kwargs):
            return VisionExtraction.model_validate(raw_case())

    pages = SimpleNamespace(total_pages=1, pages=[SimpleNamespace(page_no=1, image_path="unused")])
    result = run(pages, Client(), kb)
    assert result.fields.principal_stated.value == 10_000_000
    assert result.meta.model == "fake-vision"
    assert result.missing and not result.unaccounted_amounts


def test_retry_is_bounded(kb):
    class Client:
        model = "broken"
        calls = 0

        def complete(self, **kwargs):
            self.calls += 1
            return {"unrecognized": 1}

    client = Client()
    pages = SimpleNamespace(total_pages=1, pages=[SimpleNamespace(page_no=1, image_path="unused")])
    with pytest.raises(AppError, match="EXTRACTION_SCHEMA_INVALID"):
        run(pages, client, kb)
    assert client.calls == 2


def test_quote_must_exist(kb):
    raw = raw_case()
    raw["fields"]["principal_stated"]["evidence"]["quote"] = "Bịa bằng chứng"
    with pytest.raises(ValueError):
        process(VisionExtraction.model_validate(raw), kb.intake, "fake")


def test_same_amount_elsewhere_is_not_hidden(extracted, kb):
    extracted.clauses[1].text += " Phí khác 10.000.000đ."
    findings = find_unaccounted(extracted, kb.intake.money_units)
    assert len(findings) == 1 and findings[0].amount == 10_000_000


def test_broad_quote_does_not_hide_an_unmapped_fee(extracted, kb):
    extracted.clauses[2].text += " Phí thêm 500.000đ."
    repayment = extracted.fields.repayment
    # Evidence là bất biến (FrozenContractModel): tạo bản mới thay vì gán.
    repayment.evidence = repayment.evidence.model_copy(update={"quote": extracted.clauses[2].text})
    findings = find_unaccounted(extracted, kb.intake.money_units)
    assert len(findings) == 1 and findings[0].amount == 500_000


def test_redaction_keeps_quote_valid_and_money(kb):
    raw = raw_case()
    raw["clauses"][0]["text"] += " CCCD: 012345678901; SĐT: 0912345678."
    result = process(VisionExtraction.model_validate(raw), kb.intake, "fake")
    serialized = result.model_dump_json()
    assert "012345678901" not in serialized and "0912345678" not in serialized
    assert "[CCCD]" in serialized and "[SĐT]" in serialized
    assert redact("Khoản vay 10000000000đ", kb.intake.pii_patterns) == "Khoản vay 10000000000đ"
