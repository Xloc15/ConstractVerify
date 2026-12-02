import unicodedata
from dataclasses import dataclass
from pathlib import Path

import pymupdf
from PIL import Image


@dataclass
class RenderedPage:
    image: Image.Image
    text: str
    issues: list[str]


def text_issues(text: str) -> list[str]:
    """Reject obviously broken layers; passing is not proof of semantic correctness."""
    issues = []
    if sum(c.isalnum() for c in text) < 25:
        issues.append("PDF_TEXT_SPARSE")
    if any(
        c == "�"
        or unicodedata.category(c) in {"Co", "Cs"}
        or (unicodedata.category(c) == "Cc" and c not in "\n\r\t")
        for c in text
    ):
        issues.append("PDF_TEXT_ENCODING")
    if "(cid:" in text or any(len(w) > 80 for w in text.split()):
        issues.append("PDF_TEXT_MAPPING")
    return issues


def read_document(path: Path, remaining: int) -> list[RenderedPage]:
    with pymupdf.open(path) as document:
        if document.needs_pass or not 1 <= len(document) <= remaining:
            raise ValueError("Encrypted PDF or invalid page count")
        pages = []
        for page in document:
            scale = 2000 / max(page.rect.width, page.rect.height)
            pix = page.get_pixmap(matrix=pymupdf.Matrix(scale, scale), alpha=False)
            image = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
            text = page.get_text(sort=True)
            issues = text_issues(text)
            trace = page.get_texttrace()
            if any(span.get("type") == 3 or span.get("opacity", 1) < 0.5 for span in trace):
                issues.append("PDF_HIDDEN_TEXT")
            visible = sum(len(span.get("chars", [])) for span in trace if span.get("type") != 3)
            if visible and sum(not c.isspace() for c in text) < visible * 0.7:
                issues.append("PDF_TEXT_INCOMPLETE")
            # A sizeable raster region may contain text absent from the layer.
            if any(
                pymupdf.Rect(im["bbox"]).get_area() > page.rect.get_area() * 0.2
                for im in page.get_image_info()
            ):
                issues.append("PDF_RASTER_REGION")
            pages.append(RenderedPage(image, text, issues))
        return pages


def render(path: Path, remaining: int) -> list[Image.Image]:
    """Compatibility for image-only callers."""
    return [p.image for p in read_document(path, remaining)]
