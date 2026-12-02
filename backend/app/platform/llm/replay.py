"""Replay (DEMO_MODE): phát lại response đã ghi; Recording: gọi client thật rồi ghi lại.

Khóa = sha256(response_model, prompt, feedback, sha256 từng ảnh). Đổi prompt thì phải ghi lại cache.
Không ghi API key hay ảnh vào cache, chỉ ghi output đã validate.
"""

import hashlib
import json
from pathlib import Path

from app.contracts.errors import AppError


def request_key(prompt, response_model, images=(), feedback=None) -> str:
    h = hashlib.sha256()
    for part in (response_model.__name__, prompt, feedback or ""):
        h.update(part.encode("utf-8"))
        h.update(b"\0")
    for image in images:
        h.update(hashlib.sha256(Path(image).read_bytes()).digest())
    return h.hexdigest()


class ReplayLLM:
    def __init__(self, directory: Path, model: str = "replay"):
        self.directory = Path(directory)
        self.model = model
        marker = self.directory / "extraction_transport.json"
        self.vision_pages_extraction = (
            marker.is_file() and json.loads(marker.read_text(encoding="utf-8")).get("version") == 4
        )
        self.ocr_extraction = (
            marker.is_file() and json.loads(marker.read_text(encoding="utf-8")).get("version") == 3
        )
        self.compact_extraction = (
            marker.is_file() and json.loads(marker.read_text(encoding="utf-8")).get("version") == 2
        )

    def complete(self, *, prompt, response_model, images=(), feedback=None):
        path = self.directory / f"{request_key(prompt, response_model, images, feedback)}.json"
        if not path.is_file():
            raise AppError(
                "LLM_REPLAY_MISS",
                "Chế độ demo chưa có dữ liệu ghi sẵn cho hợp đồng này.",
                {"response_model": response_model.__name__},
            )
        return response_model.model_validate(json.loads(path.read_text(encoding="utf-8")))


class RecordingLLM:
    """Bọc client thật; mỗi response hợp lệ được ghi vào `directory` để ReplayLLM dùng lại."""

    def __init__(self, inner, directory: Path):
        self.inner = inner
        self.directory = Path(directory)
        self.vision_pages_extraction = getattr(inner, "vision_pages_extraction", False)
        self.request_max_calls = getattr(inner, "request_max_calls", 26)
        self.request_budget_s = getattr(inner, "request_budget_s", 300)
        self.compact_extraction = getattr(inner, "compact_extraction", False)
        self.ocr_extraction = getattr(inner, "ocr_extraction", False)

    @property
    def model(self):
        return self.inner.model

    def complete(self, *, prompt, response_model, images=(), feedback=None):
        result = self.inner.complete(
            prompt=prompt, response_model=response_model, images=images, feedback=feedback
        )
        self.directory.mkdir(parents=True, exist_ok=True)
        if self.ocr_extraction or images:
            (self.directory / "extraction_transport.json").write_text(
                json.dumps(
                    {
                        "version": 4
                        if self.vision_pages_extraction
                        else 3
                        if self.ocr_extraction
                        else 2
                        if self.compact_extraction
                        else 1
                    }
                ),
                encoding="utf-8",
            )
        key = request_key(prompt, response_model, images, feedback)
        (self.directory / f"{key}.json").write_text(
            result.model_dump_json(indent=2), encoding="utf-8"
        )
        return result
