"""Local OCR never uploads pages; the configured Vision client may receive them later."""

import os
import re
import threading
import unicodedata
from pathlib import Path

from app.contracts.errors import AppError

from .compact_schema import ReadClause

_lock = threading.Lock()
_engine = None


def model_directory():
    return Path(os.getenv("OCR_MODEL_DIR") or Path(__file__).resolve().parents[3] / ".cache/ocr")


def _get_engine():
    global _engine
    if _engine is None:
        try:
            from .tesseract_vi import VietnameseOCR

            _engine = VietnameseOCR()
        except Exception:
            raise AppError(
                "OCR_NOT_READY",
                "Chưa khởi tạo được OCR tiếng Việt. Chạy scripts/prepare_ocr.py để kiểm tra model.",
            ) from None
    return _engine


def prepare():
    """Explicit setup command downloads/caches models before users upload documents."""
    from .tesseract_vi import prepare_model

    prepare_model()
    with _lock:
        _get_engine()


def page_clauses(result, page_no):
    texts = list(result.txts or ())
    scores = list(result.scores or ())
    if not texts or len(scores) != len(texts):
        raise AppError("OCR_PAGE_UNREADABLE", "Không đọc được chữ ở trang này.", {"page": page_no})
    if sum(len(t.strip()) for t in texts) < 8 or sum(scores) / len(scores) < 0.6:
        raise AppError(
            "OCR_PAGE_UNREADABLE", "Chữ ở trang này chưa đủ rõ để đối chiếu.", {"page": page_no}
        )
    # Keep the OCR reading order, every non-empty line and its page. Group adjacent
    # lines, without guessing missing words, silently correcting amounts or truncating text.
    clauses, uncertain, lines, confidence = [], {}, [], []

    def flush():
        if lines:
            clauses.append(ReadClause(page=page_no, kind="article", text="\n".join(lines)))
            low = [line for line, score in zip(lines, confidence, strict=True) if score < 0.8]
            if low:
                uncertain[len(clauses)] = low
            lines.clear()
            confidence.clear()

    for text, score in zip(texts, scores, strict=True):
        text = text.strip()
        if not text:
            continue
        heading = "".join(
            c
            for c in unicodedata.normalize("NFD", text.lower().replace("đ", "d"))
            if not unicodedata.combining(c)
        )
        if lines and (
            re.match(r"^d[i]?eu\s+\d+", heading)
            or (sum(map(len, lines)) > 1800 and re.match(r"^\d+(?:\.\d+)+[. ]", text))
        ):
            flush()
        lines.append(text)
        confidence.append(score)
    flush()
    return clauses, uncertain


class ReadPagesResult:
    def __init__(self, clauses, uncertain, readings):
        self.clauses, self.uncertain, self.readings = clauses, uncertain, readings

    def __iter__(self):
        yield self.clauses
        yield self.uncertain


def read_pages(pages):
    import hashlib
    from types import SimpleNamespace

    from app.contracts.reading import PageReading

    clauses, uncertain, readings = [], {}, []
    engine = None
    with _lock:
        for page in pages.pages:
            text_layer = getattr(page, "pdf_text", None)
            layer_issues = getattr(page, "pdf_text_issues", [])
            method = "pdf_text" if text_layer and not layer_issues else "ocr"
            try:
                if method == "pdf_text":
                    texts = [line for line in text_layer.splitlines() if line.strip()]
                    output = SimpleNamespace(txts=texts, scores=[1.0] * len(texts))
                else:
                    if engine is None:
                        engine = _get_engine()
                    output = engine(page.image_path)
            except AppError:
                raise
            except Exception:
                raise AppError(
                    "OCR_PAGE_FAILED", "OCR chưa xử lý được trang này.", {"page": page.page_no}
                ) from None
            items, low = page_clauses(output, page.page_no)
            original = text_layer if method == "pdf_text" else "\n".join(output.txts)

            # No character loss is allowed in chunking (only whitespace layout changes).
            def compact(s):
                return "".join(s.split())

            if compact(original) != compact("".join(c.text for c in items)):
                raise AppError("READING_TEXT_LOSS", "Văn bản chưa được giữ đầy đủ khi chia đoạn.")
            ids = [f"c{len(clauses) + i + 1}" for i in range(len(items))]
            issues = list(layer_issues) + (["OCR_LOW_CONFIDENCE"] if low else [])
            readings.append(
                PageReading(
                    page=page.page_no,
                    method=method,
                    raw_text=original,
                    sha256=hashlib.sha256(original.encode()).hexdigest(),
                    characters=len(original),
                    clause_ids=ids,
                    quality_issues=issues,
                    uncertain_lines=[line for group in low.values() for line in group],
                    article_labels=re.findall(r"(?im)^\s*Điều\s+(\d+)\b", original),
                )
            )
            uncertain.update({len(clauses) + i: lines for i, lines in low.items()})
            clauses.extend(items)
    if sum(len(c.text) for c in clauses) > 100_000:
        raise AppError("OCR_TEXT_LIMIT", "Hồ sơ có quá nhiều chữ cho một lượt phân tích.")
    return ReadPagesResult(clauses, uncertain, readings)
