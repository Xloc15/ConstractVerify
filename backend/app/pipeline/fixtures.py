"""EXTRACTION_MODE=fixture: nhận diện case theo sha256 của ảnh upload (Phan_cong §3.4).

Cấu trúc một case: `<case>/images/*`, `extraction.json`, `classification.json`,
`confirmed.json`, `confirm_edits.json`, `expected_analysis.json`, `llm/clause_analysis.json`
(response LLM #2 giả). File nào thiếu thì bỏ qua.
"""

import hashlib
import json
from pathlib import Path
from typing import Any

from app.contracts.errors import AppError


class FixtureCatalog:
    def __init__(self, root: Path):
        self.root = Path(root)
        self.by_hash: dict[str, str] = {}
        if not self.root.is_dir():
            return
        for case in sorted(p for p in self.root.iterdir() if p.is_dir()):
            for image in sorted((case / "images").glob("*")) if (case / "images").is_dir() else []:
                digest = hashlib.sha256(image.read_bytes()).hexdigest()
                # Hai case dùng chung ảnh: case xếp trước (theo tên) thắng.
                self.by_hash.setdefault(digest, case.name)

    def cases(self) -> list[str]:
        if not self.root.is_dir():
            return []
        return sorted(p.name for p in self.root.iterdir() if (p / "extraction.json").is_file())

    def match(self, digests: list[str]) -> str:
        for digest in digests:
            if digest in self.by_hash:
                return self.by_hash[digest]
        raise AppError(
            "EXTRACTION_FIXTURE_NOT_FOUND",
            "Chế độ fixture chỉ nhận ảnh mẫu trong bộ test "
            "(backend/tests/fixtures/cases/*/images).",
        )

    def path(self, case_id: str, name: str) -> Path:
        if "/" in case_id or "\\" in case_id or case_id.startswith("."):
            raise AppError("DEV_CASE_INVALID", "Mã case không hợp lệ.")
        return self.root / case_id / name

    def load(self, case_id: str, name: str) -> Any | None:
        path = self.path(case_id, name)
        if not path.is_file():
            return None
        return json.loads(path.read_text(encoding="utf-8"))

    def require(self, case_id: str, name: str) -> Any:
        data = self.load(case_id, name)
        if data is None:
            raise AppError(
                "DEV_CASE_NOT_FOUND", "Không tìm thấy case.", {"case_id": case_id, "file": name}
            )
        return data
