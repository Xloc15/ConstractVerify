"""Download local OCR weights and verify initialization; no documents/API key required."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app.contracts.errors import AppError
from app.modules.extraction.local_ocr import prepare
from app.modules.extraction.tesseract_vi import directory

try:
    prepare()
except AppError as exc:
    print(f"{exc.code}: {exc.message_vi}")
    raise SystemExit(1) from None
print(
    f"OCR ready: Tesseract LSTM Vietnamese (vie), model checksum verified, CPU; cache: {directory()}"
)
