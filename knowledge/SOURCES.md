# Nguồn pháp luật (Lộc)

> **Trạng thái: CHƯA XÁC MINH.** Toàn bộ `legal_chunks.jsonl` hiện là **bản tóm tắt**
> (`text_kind: summary_unverified`), soạn từ tra cứu sơ bộ ngày 25/11/2026, **không phải nguyên văn**.
> `url_nguon` đã trỏ tới văn bản cụ thể (03/12/2026): BLDS 2015 → vanban.chinhphu.vn; BLHS 2015 →
> thuvienphapluat.vn; NQ 01/2019 → tapchitoaan.vn; NQ 01/2021 → lsvn.vn; Luật BVQLNTD 2023 → bản Công báo
> trên binhphuoc.gov.vn. Nội dung vẫn là tóm tắt: cần chép nguyên văn (bản PDF Chính phủ là ảnh scan, cần OCR).
> Mọi quy tắc trong `rules.yaml` giữ `verified: false` cho tới khi người có chuyên môn pháp lý duyệt (ADR 0002).

| chunk_id | Văn bản | Việc cần làm |
|---|---|---|
| `blds2015-d463` | BLDS 2015 (91/2015/QH13) Điều 463 | Chép nguyên văn, URL |
| `blds2015-d466-k4`, `-k5` | BLDS 2015 Điều 466 k4, k5 | Chép nguyên văn; xác nhận mức 150% |
| `blds2015-d468-k1`, `-k2` | BLDS 2015 Điều 468 | Chép nguyên văn; ngày hiệu lực của trần 20% |
| `blds2015-d470-k1`, `-k2` | BLDS 2015 Điều 470 | Chép nguyên văn |
| `blds2015-d418` | BLDS 2015 Điều 418 | Chép nguyên văn |
| `blhs2015-d201` | BLHS 2015 sửa đổi 2017, Điều 201 | Chép nguyên văn; mức thu lợi bất chính |
| `nq01-2021-hdtp` | NQ 01/2021/NQ-HĐTP | Tách theo điều; điều về khoản phí tính vào lãi, cách tính thu lợi bất chính |
| `nq01-2019-hdtp` | NQ 01/2019/NQ-HĐTP | Tách theo điều (lãi trong hạn, quá hạn, phạt vi phạm) |
| `bvqlntd2023-d23`, `-d25` | Luật BVQLNTD 2023 (19/2023/QH15) | Xác minh số điều; khi nào áp cho quan hệ vay |

## Quy trình duyệt

1. Người duyệt (giảng viên / người có chuyên môn luật) đối chiếu nguồn chính thức.
2. Thay `text` bằng nguyên văn, đổi `text_kind: verbatim`, điền URL cụ thể.
3. Với quy tắc trong `rules.yaml`: điền `verified_by`, `verified_role`, `verified_date`, `review_evidence`, rồi mới đặt `verified: true`.
4. AI chỉ được đặt `review_status: approve_pending_human`.

| Ngày tra | Người tra | Người duyệt | Ghi chú |
|---|---|---|---|
| 25/11/2026 | Nhóm (sơ bộ) | (chưa có) | Tóm tắt, chưa nguyên văn |
