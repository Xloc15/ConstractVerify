"""Cửa vào duy nhất của module `ingest` (người làm: Hưng).

Chữ ký hàm: docs/ConstractVerify_Phan_cong.md §3.2. File nội bộ của module do người làm tự quyết.
"""

from pathlib import Path
from uuid import uuid4

from app.contracts.errors import AppError
from app.contracts.ingest import Page, PageSet, UploadedFile
from app.contracts.upload_limits import (
    MAX_UPLOAD_BYTES,
    MAX_UPLOAD_FILES,
    MAX_UPLOAD_MB,
    MAX_UPLOAD_PAGES,
)

from .images import read_image
from .pdf import RenderedPage, read_document
from .quality import measure


def run(files: list[UploadedFile], order: list[int]) -> PageSet:
    if not files or len(files) > MAX_UPLOAD_FILES or sorted(order) != list(range(len(files))):
        raise AppError(
            "INGEST_ORDER_INVALID", f"Chọn 1–{MAX_UPLOAD_FILES} file và sắp thứ tự không trùng."
        )
    paths = [Path(file.path).resolve(strict=True) for file in files]
    if sum(path.stat().st_size for path in paths) > MAX_UPLOAD_BYTES:
        raise AppError("INGEST_TOO_LARGE", f"Tổng dung lượng tối đa là {MAX_UPLOAD_MB} MB.")
    pages, created = [], []
    try:
        for index in order:
            path = paths[index]
            with path.open("rb") as stream:
                is_pdf = stream.read(5) == b"%PDF-"
            sources = (
                read_document(path, MAX_UPLOAD_PAGES - len(pages))
                if is_pdf
                else [RenderedPage(read_image(path), "", [])]
            )
            for source in sources:
                img = source.image
                if len(pages) >= MAX_UPLOAD_PAGES:
                    raise AppError("INGEST_TOO_MANY_PAGES", f"Tối đa {MAX_UPLOAD_PAGES} trang.")
                quality = measure(img)
                number = len(pages) + 1
                if quality.is_blurry:
                    raise AppError("INGEST_BLURRY", "Ảnh quá mờ, hãy chụp lại.", {"page": number})
                output = path.parent / f"normalized-{uuid4().hex}.jpg"
                img.save(output, "JPEG", quality=90, exif=b"")
                created.append(output)
                pages.append(
                    Page(
                        page_no=number,
                        image_path=str(output),
                        width=img.width,
                        height=img.height,
                        quality=quality,
                        pdf_text=source.text if is_pdf else None,
                        pdf_text_issues=source.issues,
                    )
                )
        return PageSet(pages=pages, total_pages=len(pages))
    except Exception as exc:
        for output in created:
            output.unlink(missing_ok=True)
        if isinstance(exc, AppError):
            raise
        raise AppError("INGEST_INVALID_FILE", "Không đọc được ảnh/PDF này.") from None
