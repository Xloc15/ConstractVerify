from pathlib import Path

import pymupdf
from PIL import Image


def render(path: Path, remaining: int) -> list[Image.Image]:
    with pymupdf.open(path) as document:
        if document.needs_pass or not 1 <= len(document) <= remaining:
            raise ValueError("Encrypted PDF or invalid page count")
        images = []
        for page in document:
            scale = 2000 / max(page.rect.width, page.rect.height)
            pix = page.get_pixmap(matrix=pymupdf.Matrix(scale, scale), alpha=False)
            images.append(Image.frombytes("RGB", (pix.width, pix.height), pix.samples))
        return images
