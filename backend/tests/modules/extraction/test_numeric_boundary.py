import json

import pytest
from test_compact import transport
from test_vision_pages import setup

from app.contracts.prepayment import normalize_prepayment
from app.modules.extraction.adapter import convert
from app.modules.extraction.compact_schema import CompactVision
from app.modules.extraction.service import run


@pytest.mark.parametrize("rate", [[], {}, "NaN", "sNaN", "Infinity", "-Infinity"])
def test_bad_rate_reaches_controlled_recovery(rate, tmp_path, kb):
    data, _ = transport()
    quote = "Lãi suất vay: 12%/năm. Không được vượt quá 20%/năm."
    data["clauses"][0]["text"] += "\n" + quote
    data["fields"] = [f for f in data["fields"] if f["path"] != "fields.interest"]
    data["fields"].append(
        {
            "path": "fields.interest",
            "clause": 1,
            "quote": quote,
            "status": "found",
            "value_json": json.dumps(
                {
                    "kind": "rate",
                    "rate": rate,
                    "period": "year",
                    "method": "on_initial",
                    "base": "principal_stated",
                }
            ),
        }
    )
    # Mapping rejects the bad proposal instead of throwing decimal.InvalidOperation.
    with pytest.raises(ValueError):
        convert(CompactVision.model_validate(data))
    pages, chain, _ = setup(data, tmp_path)
    result = run(pages, chain, kb)
    assert result.fields.interest.value is None
    assert result.recovery_issues
    assert result.fields.principal_stated.value is not None


@pytest.mark.parametrize(
    "kind,amount",
    [("rate", []), ("rate", {}), ("rate", "bad"), ("rate", "NaN"), ("fixed_amount", {}), ([], 0)],
)
def test_prepayment_normalizer_rejects_malformed_input(kind, amount):
    with pytest.raises(ValueError):
        normalize_prepayment(
            {"allowed": "yes", "fee_kind": kind, "fee_rate": amount, "fee_amount": amount}
        )


def test_explicit_zero_and_normal_rate_unchanged():
    assert (
        normalize_prepayment({"allowed": "yes", "fee_kind": "rate", "fee_rate": "0"})["fee_kind"]
        == "none"
    )
    assert (
        normalize_prepayment({"allowed": "yes", "fee_kind": "rate", "fee_rate": "0.02"})["fee_kind"]
        == "rate"
    )


def test_usable_pdf_uses_text_without_image_calls(tmp_path, kb):
    from app.modules.extraction.config import ExtractionConfig

    data, _ = transport()
    original = data["clauses"]
    pages, chain, client = setup(data, tmp_path)
    numbers = [p.page_no for p in pages.pages]
    for page in pages.pages:
        page.pdf_text = "\n".join(c["text"] for c in original if c["page"] == page.page_no)
        page.pdf_text_issues = []
    for collection in ("fields", "money_items", "signals"):
        for item in data[collection]:
            item["clause"] = numbers.index(original[item["clause"] - 1]["page"]) + 1
    result = run(pages, chain, kb, config=ExtractionConfig(transport="compact"))
    assert result.fields.principal_stated.value == 10000000
    assert client.calls == [[]]
    assert all(p.method == "pdf_text" for p in result.page_readings)
