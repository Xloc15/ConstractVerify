"""Cửa vào duy nhất của module `ingest` (người làm: Hưng).

Chữ ký hàm: docs/ConstractVerify_Phan_cong.md §3.2. File nội bộ của module do người làm tự quyết.
"""

from app.contracts.ingest import PageSet, UploadedFile


def run(files: list[UploadedFile], order: list[int]) -> PageSet:
    raise NotImplementedError
