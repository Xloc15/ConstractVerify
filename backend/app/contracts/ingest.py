"""Module ingest: file upload và PageSet (Data_Contracts §3, Kien_truc §2 mục 0).

Data_Contracts §3 để chi tiết `PageSet` cho người làm `ingest` (Hưng) quyết.
Bản này theo ví dụ ở Kien_truc §2 mục 0; Hưng được thêm hoặc đổi trường qua PR.
"""

from typing import Annotated

from pydantic import Field

from app.contracts.base import SCHEMA_VERSION, ContractModel, SchemaVersion


class UploadedFile(ContractModel):
    """Một file người dùng tải lên, đã lưu vào thư mục tạm của phiên.

    Chưa có đặc tả: đây là bản tối thiểu để `ingest.run` có input. Hưng chốt lại.
    """

    filename: str
    content_type: str
    """`image/jpeg`, `image/png`, `image/heic`, `application/pdf`."""
    size_bytes: Annotated[int, Field(ge=0)]
    path: str
    """Đường dẫn file trong thư mục tạm của phiên (platform/storage)."""


class PageQuality(ContractModel):
    sharpness: float
    """Phương sai Laplacian. Càng cao càng nét."""
    is_blurry: bool
    """Dưới ngưỡng "nên chụp lại": chỉ cảnh báo, không chặn (Design.md §7.4).
    Ngưỡng "quá mờ, chặn" trả lỗi `INGEST_BLURRY`, không nằm trong object này."""
    glare_ratio: Annotated[float, Field(ge=0, le=1)]
    warnings: list[str] = []
    """Mã cảnh báo, ví dụ `GLARE`. Câu hiển thị lấy từ template."""


class Page(ContractModel):
    page_no: Annotated[int, Field(ge=1)]
    image_path: str
    width: Annotated[int, Field(gt=0)]
    height: Annotated[int, Field(gt=0)]
    quality: PageQuality


class PageSet(ContractModel):
    schema_version: SchemaVersion = SCHEMA_VERSION
    pages: list[Page]
    total_pages: Annotated[int, Field(ge=1)]
