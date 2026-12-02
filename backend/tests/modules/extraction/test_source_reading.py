from types import SimpleNamespace

from app.modules.extraction.vision_reader import VisionPage, read_pages
from app.modules.ingest.pdf import text_issues


def test_text_layer_quality_rejects_corruption_not_vietnamese():
    text = "Bên B không phải trả trước hạn khi chưa đồng ý. Lãi 12,5%/năm; tiền 8.000.000đ."
    assert text_issues(text) == []
    assert "PDF_TEXT_ENCODING" in text_issues(text + "�")
    assert "PDF_TEXT_SPARSE" in text_issues("...")


def test_mixed_pdf_preserves_text_and_only_sends_unusable_pages(tmp_path):
    text = "Điều 1. Bên vay không phải trả trước hạn.\nĐiều 10. Phần cuối vẫn còn."
    rows = []
    for n in range(1, 4):
        path = tmp_path / f"p{n}.jpg"
        path.write_bytes(str(n).encode())
        rows.append(
            SimpleNamespace(
                page_no=n,
                image_path=str(path),
                pdf_text=text if n == 1 else None,
                pdf_text_issues=[],
            )
        )

    class Client:
        model = "mock"
        calls = []

        def complete(self, **kw):
            self.calls.extend(kw["images"])
            return VisionPage(
                readable=True,
                blocks=[
                    dict(kind="note", text="Không thu phí. Phần cuối vẫn còn.", uncertain=False)
                ],
            )

    client = Client()
    result = read_pages(SimpleNamespace(pages=rows), client)
    assert result.readings[0].raw_text == text
    assert result.readings[0].article_labels == ["1", "10"]
    assert len(client.calls) == 2
    assert [p.method for p in result.readings] == ["pdf_text", "vision", "vision"]
    assert result.clauses[-1].kind == "note"
