"""Vietnamese OCR, pinned official language data. No language-model rewriting."""

import hashlib
import os
from pathlib import Path
from types import SimpleNamespace

from app.contracts.errors import AppError

MODEL_URL = "https://raw.githubusercontent.com/tesseract-ocr/tessdata_fast/main/vie.traineddata"
MODEL_SHA256 = "79df64caf7bcfb2a27df5042ecb6121e196eada34da774956995747636d5bfa1"


def directory():
    return Path(
        os.getenv("OCR_TESSDATA_DIR") or Path(__file__).resolve().parents[3] / ".cache/tessdata"
    )


def prepare_model():
    """Explicit setup only: no surprise downloads inside an upload request."""
    import httpx

    dest = directory() / "vie.traineddata"
    if dest.exists() and hashlib.sha256(dest.read_bytes()).hexdigest() == MODEL_SHA256:
        return
    with httpx.Client(timeout=90, follow_redirects=True) as client:
        response = client.get(MODEL_URL)
        response.raise_for_status()
    if hashlib.sha256(response.content).hexdigest() != MODEL_SHA256:
        raise RuntimeError("OCR model checksum mismatch; do not use an unreviewed model")
    dest.parent.mkdir(parents=True, exist_ok=True)
    temporary = dest.with_suffix(".download")
    temporary.write_bytes(response.content)
    temporary.replace(dest)


class VietnameseOCR:
    def __init__(self):
        from tesserocr import OEM, PSM, PyTessBaseAPI

        path = directory() / "vie.traineddata"
        if not path.exists() or hashlib.sha256(path.read_bytes()).hexdigest() != MODEL_SHA256:
            raise AppError(
                "OCR_NOT_READY", "Chạy scripts/prepare_ocr.py để chuẩn bị OCR tiếng Việt."
            )
        self.api = PyTessBaseAPI(path=str(directory()), lang="vie", oem=OEM.LSTM_ONLY, psm=PSM.AUTO)

    def __call__(self, path):
        from PIL import Image
        from tesserocr import RIL

        with Image.open(path) as image:
            self.api.SetImage(image)
            self.api.Recognize()
            iterator = self.api.GetIterator()
            rows = []
            if iterator:
                while True:
                    text = iterator.GetUTF8Text(RIL.TEXTLINE)
                    if text and text.strip():
                        rows.append(
                            (
                                iterator.BoundingBox(RIL.TEXTLINE),
                                text.rstrip("\n"),
                                iterator.Confidence(RIL.TEXTLINE) / 100,
                            )
                        )
                    if not iterator.Next(RIL.TEXTLINE):
                        break
            self.api.Clear()
            # Restore geometric reading order when a narrow numbering gutter was
            # returned as a separate block. Preserve characters, add only whitespace.
            rows.sort(key=lambda row: ((row[0][1] + row[0][3]) / 2, row[0][0]))
            groups = []
            for box, text, score in rows:
                center = (box[1] + box[3]) / 2
                if (
                    groups
                    and abs(center - groups[-1][0]) <= min(box[3] - box[1], groups[-1][1]) * 0.45
                ):
                    groups[-1][2].append((box[0], text, score))
                else:
                    groups.append([center, box[3] - box[1], [(box[0], text, score)]])
            texts, scores = [], []
            for _, _, group in groups:
                group.sort()
                texts.append(" ".join(text for _, text, _ in group))
                scores.append(min(score for _, _, score in group))
            return SimpleNamespace(txts=texts, scores=scores)
