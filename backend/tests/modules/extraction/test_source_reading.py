from types import SimpleNamespace

from app.modules.extraction.local_ocr import page_clauses, read_pages
from app.modules.ingest.pdf import text_issues


def test_text_layer_quality_rejects_corruption_not_vietnamese():
    text = "Bên B không phải trả trước hạn khi chưa đồng ý. Lãi 12,5%/năm; tiền 8.000.000đ."
    assert text_issues(text) == []
    assert "PDF_TEXT_ENCODING" in text_issues(text + "�")
    assert "PDF_TEXT_ENCODING" in text_issues(text + "\ue000")
    assert "PDF_TEXT_SPARSE" in text_issues("...")


def test_pdf_uses_usable_layer_and_keeps_all_characters(monkeypatch):
    from app.modules.extraction import local_ocr

    text = (
        "Điều 1. Mục đích [...]\n"
        "Bên B không phải trả trước hạn.\n"
        "Điều 10. Lãi 12,5%/năm; ngày 2026-01-01."
    )

    def fail():
        raise AssertionError("usable PDF should not call OCR")

    monkeypatch.setattr(local_ocr, "_get_engine", fail)
    result = read_pages(
        SimpleNamespace(
            pages=[
                SimpleNamespace(page_no=1, pdf_text=text, pdf_text_issues=[], image_path="unused")
            ]
        )
    )
    assert result.readings[0].raw_text == text
    assert result.readings[0].article_labels == ["1", "10"]
    assert "".join(text.split()) == "".join("".join(c.text for c in result.clauses).split())


def test_mixed_pdf_and_images_use_ocr_only_when_needed(monkeypatch):
    from app.modules.extraction import local_ocr

    calls = []

    def engine(path):
        calls.append(path)
        return SimpleNamespace(txts=["Bên vay chưa đồng ý. Thời hạn [...] ngày."], scores=[0.7])

    monkeypatch.setattr(local_ocr, "_get_engine", lambda: engine)
    rows = [
        SimpleNamespace(
            page_no=1,
            pdf_text="Điều 1. Hợp đồng vay tài sản có đủ văn bản.",
            pdf_text_issues=[],
            image_path="pdf",
        ),
        SimpleNamespace(
            page_no=2,
            pdf_text="broken �",
            pdf_text_issues=["PDF_TEXT_ENCODING"],
            image_path="bad-pdf",
        ),
        SimpleNamespace(page_no=3, pdf_text=None, pdf_text_issues=[], image_path="image"),
    ]
    result = read_pages(SimpleNamespace(pages=rows))
    assert calls == ["bad-pdf", "image"]
    assert [r.method for r in result.readings] == ["pdf_text", "ocr", "ocr"]
    assert result.readings[1].uncertain_lines


def test_chunking_preserves_long_wrapped_obligation_and_tail():
    lines = [
        "Điều 3. Quyền",
        "Nội dung " * 240,
        "chỉ được thực hiện nếu bên vay đồng ý.",
        "Điều 10. Phần cuối vẫn còn.",
    ]
    chunks, _ = page_clauses(SimpleNamespace(txts=lines, scores=[1] * len(lines)), 1)
    assert "chỉ được thực hiện" in chunks[0].text
    assert "".join("".join(lines).split()) == "".join("".join(c.text for c in chunks).split())
