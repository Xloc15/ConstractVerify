"""Endpoint chỉ dùng khi phát triển (Phan_cong §6.1). Chỉ đăng ký khi APP_ENV=dev.

Đặt dưới `/api/dev` để đi qua proxy `/api` của Vite.
"""

from fastapi import APIRouter, Request
from starlette.concurrency import run_in_threadpool

from app.api.errors import call
from app.contracts.session_api import DevAnalyzeRequest, DevAnalyzeResponse, DevCase

router = APIRouter(prefix="/api/dev", tags=["dev"])


@router.get("/cases", response_model=list[DevCase])
def cases(request: Request):
    catalog = request.app.state.pipeline.catalog
    out = []
    for case in catalog.cases():
        readme = catalog.path(case, "README.md")
        out.append(
            DevCase(
                case_id=case,
                has_confirmed=catalog.path(case, "confirmed.json").is_file(),
                has_expected=catalog.path(case, "expected_analysis.json").is_file(),
                readme=readme.read_text(encoding="utf-8").strip() if readme.is_file() else None,
            )
        )
    return out


@router.post("/analyze", response_model=DevAnalyzeResponse)
async def analyze(request: Request, body: DevAnalyzeRequest):
    """`case_id` hoặc bộ object tự gửi → Report + các object trung gian, so với đáp án."""
    return await run_in_threadpool(call, request.app.state.pipeline.dev_analyze, body)
