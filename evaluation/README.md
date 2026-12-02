# evaluation/

- `dataset/dev/<case_id>/`: dùng để viết và chỉnh prompt.
- `dataset/test/<case_id>/`: **chỉ chạy 1 lần** để lấy số liệu cuối (Phan_cong.md §7, ngày 6).
- Mỗi case: `images/` + `expected.json` (phần trích xuất: Hưng; phần phân tích: Lộc).
- Không dùng hợp đồng thật của người quen.

## Script đánh giá phần phân tích (Lộc)

| Script | Đo gì | Lệnh |
|---|---|---|
| `run.py` | Kết luận đúng, recall bẫy, báo oan, khớp hạ mức, grounding trên các case có `expected_analysis.json` | `backend/.venv/Scripts/python evaluation/run.py` |
| `run_latency.py` | p50/p95 thời gian từng bước qua luồng HTTP đầy đủ (mặc định offline; `--provider real --extraction real --yes-real` để đo LLM thật) | `backend/.venv/Scripts/python evaluation/run_latency.py --runs 3` |

Kết quả ghi vào `results/analysis.json` và `results/latency.json`. Số đo ở chế độ fixture chỉ
phản ánh phần code; cần chạy chế độ real trên ảnh thật để có số liệu dự thi.
