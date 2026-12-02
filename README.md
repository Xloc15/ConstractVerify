# ConstractVerify

Trợ lý AI đọc và phân tích **hợp đồng vay** trước khi ký. Người dùng tải ảnh hoặc PDF hợp đồng lên web app, hệ thống:

1. **Đọc hợp đồng** và trích ra dòng tiền thật của khoản vay (tiền gốc, tiền thực nhận, lịch trả, các khoản phí).
2. **Tính lãi suất thực**, kể cả phần lãi bị ngụy trang thành "phí hồ sơ", "tiền cọc", khấu trừ trước khi giải ngân.
3. **Đối chiếu quy định pháp luật** và chỉ ra điều khoản bất lợi hoặc dấu hiệu lừa đảo.
4. **Giải thích bằng ngôn ngữ dễ hiểu**, có trích dẫn căn cứ, để người dùng quyết định trước khi đặt bút ký.

> Kẻ cho vay có thể đổi *tên gọi* khoản tiền, nhưng không giấu được *dòng tiền thật*.

Dự án cho MoMo Challenge — chủ đề **Chống lừa đảo** (chính), **Trợ lý AI** (phụ).

> ⚠️ ConstractVerify là **công cụ cảnh báo sớm**, không thay thế luật sư hay cơ quan có thẩm quyền.

---


## Sửa luồng đọc hợp đồng nhiều trang (01/12/2026)

Luồng mặc định trong `.env.example`: `EXTRACTION_TRANSPORT=ocr`. PDF ưu tiên lớp chữ đạt kiểm tra theo trang; ảnh dùng OCR cục bộ
(Tesseract LSTM `vie fast`, có checksum model) giữ văn bản theo trang; Vision LLM
trả dữ kiện và dẫn chứng ngắn, không phải chép lại toàn bộ hợp đồng. Ảnh và văn bản
vẫn được gửi đến provider đã cấu hình khi người dùng đồng ý phân tích.

Máy mới: cài dependency bằng `cd backend; uv sync`, rồi từ gốc repo chạy
`backend\.venv\Scripts\python.exe scripts\prepare_ocr.py` một lần để tải model (cần mạng ở lần đầu).
Nếu không có uv: tạo venv, chạy `python -m pip install -r requirements.txt`.
Sau khi đổi `.env`, dừng backend bằng Ctrl+C rồi chạy lại `scripts\run_backend.ps1`.
Log phải hiện `Extraction transport: ocr`. Không khởi động hai backend cùng cổng.

Mẫu trống vẫn được rà soát điều khoản; ô tiền/ngày trống không bị điền đoán.
Kết luận tổng có thể “chưa đủ căn cứ” dù nhánh điều khoản đã hoàn tất.
Chi tiết đợt sửa đầu: [VN01_OCR_FIX.md](docs/VN01_OCR_FIX.md).
Review mới nhất về mẫu trống, dẫn chứng và trạng thái rà soát: [VN01_REVIEW_2026-12-01.md](docs/Hung/VN01_REVIEW_2026-12-01.md).

Chi tiết review mới nhất: [AGENT1_REVIEW_2026-12-01.md](docs/Hung/AGENT1_REVIEW_2026-12-01.md).

Bản sửa schema/bằng chứng đa mẫu mới nhất: [FIX-007](docs/Hung/FIX007_EXTRACTION_RECOVERY_2026-12-01.md).

## Bản tích hợp main + Hưng (30/11/2026)

Luồng đã nối: upload tối đa **10 trang / 10 MiB** → trích xuất compact v2 →
phân loại → xác nhận từng trường → tính toán/đối chiếu → báo cáo từ `Report`.
Giữ nguyên module và các object bàn giao; knowledge pháp lý chưa được xác minh bởi người.
Không có cam kết mọi ảnh đều đọc được hay mọi hợp đồng đều đủ căn cứ kết luận.

Cấu hình khởi đầu một provider, không tự gửi hồ sơ sang hãng khác:

```dotenv
LLM_PROVIDER=real
EXTRACTION_MODE=real
VISION_LLM=gemini_native:gemini-3.5-flash-lite
TEXT_LLM=gemini_native:gemini-3.5-flash-lite
EXTRACTION_TRANSPORT=ocr
GEMINI_API_KEY=
```

`gemini_native` dùng REST native đã kiểm thử; `gemini` vẫn là endpoint tương thích OpenAI
của main. Model/khả năng dùng miễn phí phụ thuộc quyền và quota của project; thêm key
không tự bảo đảm dịch vụ miễn phí hoặc model hỗ trợ ảnh. Chỉ thêm provider dự phòng
khi chủ động chấp nhận gửi hồ sơ đến các provider đó. Giới hạn 3 mục mỗi chuỗi.

Windows: `./scripts/run_backend.ps1` dùng `backend/.venv`; terminal khác chạy
`cd frontend` rồi `npm.cmd run dev`. Sau khi đổi branch hoặc `.env`, khởi động lại backend.
Tài liệu kiểm chứng và giới hạn: [INTEGRATION_MAIN_HUNG.md](docs/INTEGRATION_MAIN_HUNG.md).

## Bắt đầu nhanh

Cần cài sẵn: **Python 3.12+** và **Node.js 20+**. Chạy các lệnh dưới đây ở thư mục gốc repo.

**Bước 1 — Cài thư viện** (chỉ làm lần đầu)

```bash
python -m venv .venv
.venv\Scripts\activate            # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
cd frontend && npm install && cd ..
```

**Bước 2 — Tạo file cấu hình và dán API key** (chỉ làm lần đầu)

```bash
copy .env.example .env            # macOS/Linux: cp .env.example .env
```

Mở `.env`, dán key vào `GEMINI_API_KEY=` (bắt buộc, lấy miễn phí tại [aistudio.google.com](https://aistudio.google.com/apikey)) và `GROQ_API_KEY=` (nên có, tại [console.groq.com](https://console.groq.com/keys)). Kiểm tra VISION_LLM/TEXT_LLM và quyền truy cập model trước khi chạy.

**Bước 3 — Chạy** (mỗi lần dùng, mở 2 terminal)

```bash
# Terminal 1 — backend
.venv\Scripts\activate            # macOS/Linux: source .venv/bin/activate
cd backend
python -m uvicorn app.main:app --reload --port 8000 --env-file ../.env
```

```bash
# Terminal 2 — frontend
cd frontend
npm run dev
```

**Bước 4 — Mở trình duyệt** tại **http://localhost:5173**, tải ảnh hợp đồng lên và xem báo cáo.
Chưa có hợp đồng? Dùng ảnh mẫu trong `backend/tests/fixtures/cases/*/images/`.

Gặp lỗi? Xem [Xử lý sự cố](#xử-lý-sự-cố). Hướng dẫn chi tiết (uv, make, kiểm tra key…) ở [Chạy web app](#chạy-web-app).

---

## Mục lục

- [Bắt đầu nhanh](#bắt-đầu-nhanh)
- [Cách hệ thống hoạt động](#cách-hệ-thống-hoạt-động)
- [Công nghệ](#công-nghệ)
- [Chạy web app](#chạy-web-app)
  - [1. Cài đặt](#1-cài-đặt)
  - [2. Cấu hình API key](#2-cấu-hình-api-key)
  - [3. Chạy backend và frontend](#3-chạy-backend-và-frontend)
  - [4. Dùng thử](#4-dùng-thử)
- [Chạy không cần API key (chế độ giả lập)](#chạy-không-cần-api-key-chế-độ-giả-lập)
- [Quản lý LLM](#quản-lý-llm)
- [Kiểm thử](#kiểm-thử)
- [Xử lý sự cố](#xử-lý-sự-cố)
- [Cấu trúc thư mục](#cấu-trúc-thư-mục)
- [Tài liệu](#tài-liệu)

---

## Cách hệ thống hoạt động

Người dùng đi qua 3 màn hình: **Tải lên → Xác nhận số liệu → Báo cáo**. Phía sau là một pipeline gồm 9 module:

```
Tải ảnh/PDF ──► 0. ingest          kiểm tra, chuẩn hoá ảnh, cảnh báo ảnh mờ           (code)
                1. extraction      đọc hợp đồng, trích số liệu + điều khoản           (LLM #1 – đọc ảnh)
                2. classify        xác định loại hợp đồng, có thuộc phạm vi không     (code)
                      │
                      ├──────────► 4b. clause_analysis  tìm điều khoản bất lợi         (LLM #2 + kho luật)
                      ▼                                  chạy nền song song
Màn Xác nhận ─► 3. confirm         người dùng kiểm tra / sửa số liệu                  (code)
                4a. rule_engine    tính lãi suất thực, so ngưỡng luật                 (code thuần)
                5. aggregate       gộp kết quả, kiểm chứng từng phát hiện             (code)
                6. explain         viết lời giải thích                                (template + LLM #3 tuỳ chọn)
                7. output_guard    kiểm tra lần cuối mọi con số trước khi hiển thị    (code)
                      ▼
                 Màn Báo cáo
```

**Nguyên tắc:** cái gì đo đếm được thì code làm. LLM chỉ đọc, phân loại và diễn đạt. Mọi con số và trích dẫn pháp luật hiển thị cho người dùng đều truy ngược được về code hoặc kho luật trong `knowledge/`. Chi tiết: [`docs/ConstractVerify_Kien_truc_va_cau_truc_repo.md`](docs/ConstractVerify_Kien_truc_va_cau_truc_repo.md).

---

## Công nghệ

| Phần | Công nghệ |
|---|---|
| Backend | Python ≥ 3.12, FastAPI, Pydantic, OpenCV, PyMuPDF, OpenAI SDK |
| Frontend | React 18, TypeScript, Vite, React Router |
| LLM | Nhiều nhà cung cấp (Gemini, Groq, OpenRouter, Mistral, …), tự chuyển bên khi hết lượt |
| Tri thức | Kho luật, danh mục bẫy, template câu chữ trong `knowledge/` (YAML/JSON) |

---

## Chạy web app

### Yêu cầu

- **Python ≥ 3.12** — [python.org](https://www.python.org/downloads/)
- **Node.js ≥ 20** — [nodejs.org](https://nodejs.org/)
- **uv** (khuyến nghị, quản lý thư viện Python) — [docs.astral.sh/uv](https://docs.astral.sh/uv/)
- **make** (tuỳ chọn; Windows thường không có, xem lệnh thay thế bên dưới)
- Ít nhất **một API key Gemini** (miễn phí tại [aistudio.google.com](https://aistudio.google.com/apikey)) để đọc ảnh hợp đồng. Thêm key **Groq** ([console.groq.com](https://console.groq.com/keys)) để phân tích điều khoản nhanh hơn.

### 1. Cài đặt

```bash
git clone <địa chỉ repo>
cd ConstractVerify
```

**Cách A — có `uv` và `make`** (macOS/Linux, hoặc Windows đã cài):

```bash
make install          # cài thư viện backend (uv sync) và frontend (npm install)
```

**Cách B — Windows không có `make`:**

Cài `uv` (PowerShell):

```powershell
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
```

Rồi cài thư viện:

```powershell
cd backend
uv sync
cd ..\frontend
npm install
cd ..
```

**Cách C — không dùng uv, chỉ dùng pip** (giống [Bắt đầu nhanh](#bắt-đầu-nhanh)):

```bash
python -m venv .venv
.venv\Scripts\activate            # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
cd frontend && npm install
```

Khi đó thay `uv run <lệnh>` ở các bước sau bằng `python -m <lệnh>` (nhớ `activate` venv trước).

> `requirements.txt` ở gốc repo liệt kê cùng thư viện với `backend/pyproject.toml`. Khi thêm thư viện mới, cập nhật cả hai file.

### 2. Cấu hình API key

```bash
cp .env.example .env          # Windows PowerShell: copy .env.example .env
```

Mở `.env`, **chỉ cần dán key vào BƯỚC 1**, phần còn lại đã cấu hình sẵn:

```ini
# BƯỚC 1 — ĐIỀN API KEY (có key bên nào điền bên đó, để trống bên không dùng)
GEMINI_API_KEY=AIza...
GROQ_API_KEY=gsk_...
OPENROUTER_API_KEY=
MISTRAL_API_KEY=
```

Model cho từng module đã được chọn sẵn qua chạy thử (`VISION_LLM`, `TEXT_LLM`). Bên nào không có key sẽ tự bị bỏ qua.

> `.env` đã nằm trong `.gitignore` — **không bao giờ commit key**, và không dán key vào `.env.example`.

Kiểm tra key trước khi chạy (tốn vài request của hạn mức miễn phí):

```bash
python scripts/check_llm.py   # hoặc: make llm-check
```

Mỗi nhóm module (`VISION_LLM`, `TEXT_LLM`) cần ít nhất một dòng `[OK]`.

### 3. Chạy backend và frontend

Mở **2 cửa sổ terminal** ở thư mục gốc repo.

**Terminal 1 — backend** (API tại http://localhost:8000):

```bash
make dev-backend
```
```powershell
# Windows không có make:
cd backend
uv run uvicorn app.main:app --reload --port 8000 --env-file ../.env
```

Chờ dòng `Application startup complete`, kiểm tra http://localhost:8000/api/health trả `{"status":"ok"}`.
Log khởi động cho biết model nào đang dùng, ví dụ `LLM vision theo thứ tự: gemini:...`.

**Terminal 2 — frontend** (giao diện tại http://localhost:5173):

```bash
make dev-frontend
```
```powershell
# Windows không có make:
cd frontend
npm run dev
```

Frontend tự chuyển mọi request `/api/*` sang backend cổng 8000, nên **phải chạy backend trước**.

### 4. Dùng thử

1. Mở **http://localhost:5173** trên trình duyệt máy tính.
2. Bấm vào nút bắt đầu ở trang chủ để sang màn **Tải lên** (`/upload`).
3. Chọn ảnh (JPG, PNG, HEIC) hoặc PDF, tổng tối đa **10 trang / 10 MiB**, sắp đúng thứ tự trang, chọn **loại bên cho vay**.
   Chưa có hợp đồng? Dùng ảnh mẫu trong `backend/tests/fixtures/cases/*/images/`.
4. Chờ hệ thống đọc (vài giây đến khoảng 1 phút tuỳ nhà cung cấp LLM).
5. Ở màn **Xác nhận**: đối chiếu số liệu với ảnh gốc bên trái, sửa các trường được tô màu (thiếu / tin cậy thấp / suy ra).
6. Xem **Báo cáo**: kết luận tổng, lãi suất thực, các phát hiện kèm trích dẫn luật. Bấm "Xóa dữ liệu" khi xong.

Dữ liệu phiên chỉ lưu tạm trên máy chạy backend và tự xoá sau 30 phút.

### Hợp đồng thuê nhà ở

Ở màn **Tải lên**, chọn **Loại hợp đồng → Hợp đồng thuê nhà ở** (không cần chọn bên cho vay).
Hệ thống đọc tiền thuê, tiền cọc, thời hạn, số ngày báo trước, điều kiện mất cọc..., cho bạn đối
chiếu với câu trích nguyên văn, rồi rà soát điều khoản theo Luật Nhà ở 2023 và Bộ luật Dân sự 2015.
Cần dịch vụ AI thật (`VISION_LLM`, `TEXT_LLM`); chế độ giả lập chưa có dữ liệu mẫu cho loại này.
Thiết kế: `docs/decisions/0005-rental-contract-plugin.md`. Đặt cọc mua nhà đất: sắp hỗ trợ.

### 5. Tài khoản và lịch sử (không bắt buộc)

**Không cần cài hay dựng CSDL khi chạy ở máy dev.** Để trống `DATABASE_URL` thì backend tự dùng
SQLite tại `data/constractverify.db`, tự tạo bảng (migration Alembic) khi khởi động, và khi
`APP_ENV=dev` tự sinh khóa mã hóa `data/constractverify.key`. Thư mục `data/` đã gitignore.
Xóa thư mục này = xóa sạch tài khoản/lịch sử thử nghiệm.

- Đăng nhập thử không cần Google: đặt `AUTH_DEV_LOGIN=true` (chỉ hiệu lực khi `APP_ENV=dev`),
  bấm **Đăng nhập** ở góc trên → **Đăng nhập thử**.
- Lưu: cuối màn **Báo cáo**, tick đồng ý → **Lưu vào lịch sử**. Xem lại ở `/history`;
  bản ghi tự xóa sau 90 ngày, không lưu ảnh.

#### Đăng nhập Google cho thành viên nhóm

Nhóm dùng **chung một OAuth client** (một bộ `GOOGLE_CLIENT_ID` / `GOOGLE_CLIENT_SECRET`).
Không có màn đăng ký riêng: lần đầu bấm **Tiếp tục với Google** là tài khoản được tạo; mỗi tài
khoản Google có lịch sử riêng.

Thành viên mới:

1. Hỏi người quản lý project Google Cloud xem app đang ở trạng thái nào (**Audience** →
   *Publishing status*):
   - **Testing**: gửi Gmail của mình để được thêm vào **Test users**. Tài khoản sở hữu project
     đăng nhập được ngay, không cần thêm.
   - **In production**: mọi tài khoản Google đều đăng nhập được, bỏ qua bước này.
2. Nhận Client ID/Secret qua kênh riêng (tin nhắn riêng, trình quản lý mật khẩu), dán vào `.env`:
   ```
   GOOGLE_CLIENT_ID=xxxx.apps.googleusercontent.com
   GOOGLE_CLIENT_SECRET=GOCSPX-xxxx
   ```
   Không commit, không dán vào issue/PR/chat nhóm công khai. `.env` đã nằm trong gitignore.
3. Khởi động lại backend (backend chỉ đọc `.env` lúc khởi động), mở **http://localhost:5173**.
   Phải đúng `localhost:5173`: mở bằng `127.0.0.1`, cổng khác hay IP mạng LAN thì Google báo
   `redirect_uri_mismatch`.
4. Gặp màn *"Google hasn't verified this app"* thì bấm **Continue** (bình thường khi app ở chế độ Testing).

Người quản lý project Google Cloud (Google Cloud Console → **Google Auth Platform** /
**APIs & Services**):

| Việc | Ở đâu |
|---|---|
| Thêm thành viên (tối đa 100 khi Testing) | **Audience** → **Test users** → **Add users** |
| Cho mọi tài khoản Google đăng nhập | **Audience** → **Publish app** (scope chỉ `openid email profile` nên không cần Google duyệt) |
| Thêm địa chỉ chạy app (cổng khác, tên miền khi deploy) | **Clients** → OAuth client → **Authorized redirect URIs** thêm `<địa chỉ>/api/auth/google/callback`, rồi đặt `GOOGLE_REDIRECT_URI` giống hệt trong `.env` của máy đó |
| Secret bị lộ | **Clients** → OAuth client → thêm secret mới, gửi lại cho nhóm, xóa secret cũ |

Tạo OAuth client lần đầu: tạo project → **OAuth consent screen** (External, điền tên app và
email) → **Clients** → **Create client** loại **Web application**, *Authorized JavaScript
origins* `http://localhost:5173`, *Authorized redirect URIs*
`http://localhost:5173/api/auth/google/callback`.

Lỗi thường gặp:

| Hiện tượng | Nguyên nhân |
|---|---|
| Không thấy nút **Tiếp tục với Google** | `.env` thiếu Client ID/Secret, hoặc chưa khởi động lại backend |
| Google báo `redirect_uri_mismatch` | Mở app không phải ở `http://localhost:5173`, hoặc `GOOGLE_REDIRECT_URI` không khớp Google Cloud |
| Google báo *Access blocked* / `access_denied` | App đang ở **Testing** và email chưa có trong **Test users** |
| App báo "Phiên đăng nhập đã hết hạn" | Mất quá 10 phút ở màn Google, hoặc bấm lại nút Back; đăng nhập lại |
- Chạy thật dùng Postgres: `DATABASE_URL=postgresql+psycopg://user:pass@host:5432/db` và
  `HISTORY_ENCRYPTION_KEY` (bắt buộc khi `APP_ENV` khác `dev`). Cùng bộ migration, không cần lệnh tay.

Thiết kế và các điểm đã chốt: `docs/decisions/0004-accounts-history-chat.md`.

---

## Chạy không cần API key (chế độ giả lập)

Dùng khi phát triển giao diện hoặc demo không có mạng. Trong `.env`:

```ini
LLM_PROVIDER=fake
EXTRACTION_MODE=fixture
```

Ở chế độ này hệ thống **không gọi LLM**, mà trả kết quả soạn sẵn. Chỉ nhận đúng các ảnh mẫu trong `backend/tests/fixtures/cases/*/images/`; tải ảnh khác sẽ báo lỗi `EXTRACTION_FIXTURE_NOT_FOUND`.

---

## Quản lý LLM

Hệ thống có 3 chỗ dùng LLM, chia làm 2 nhóm cấu hình trong `.env`:

| Biến | Module | Yêu cầu model |
|---|---|---|
| `VISION_LLM` | `extraction` (LLM #1 – đọc ảnh hợp đồng) | Đọc được ảnh |
| `TEXT_LLM` | `clause_analysis` (LLM #2) + `explain` (LLM #3, tắt mặc định) | Xử lý chữ |

Mỗi biến là danh sách `bên:model` theo **thứ tự ưu tiên**. Bên đầu hết lượt (429), sai key hay mất kết nối thì hệ thống **tự chuyển sang bên tiếp theo** và tạm bỏ qua bên lỗi (2 phút với hết lượt, 1 giờ với key/model sai).

**Thêm nhà cung cấp mới:**

| Trường hợp | Cần làm |
|---|---|
| Bên có sẵn: `gemini`, `groq`, `openrouter`, `mistral`, `anthropic`, `deepseek`, `openai`, `fosta` | Thêm `<BÊN>_API_KEY=...` và mục `<bên>:<model>` vào chuỗi |
| Bên khác có API tương thích OpenAI | Thêm `<BÊN>_API_KEY=...` + `<BÊN>_BASE_URL=...` (lấy trong tài liệu của bên đó) và mục vào chuỗi |
| Bên báo lỗi định dạng JSON | Thêm `<BÊN>_JSON_MODE=prompt` |
| Muốn module đọc ảnh và module xử lý chữ dùng key khác nhau của cùng một bên | Thêm tiền tố: `VISION_GEMINI_API_KEY=...`, `TEXT_GEMINI_API_KEY=...` |

**Công cụ:**

```bash
python scripts/list_models.py   # liệt kê model mà key của bạn dùng được (không tốn lượt)
python scripts/check_llm.py     # gọi thử từng model trong chuỗi: kết nối, đọc ảnh, định dạng JSON
```

**Lưu ý về key miễn phí:**
- Hạn mức Gemini free mỗi ngày nhỏ — nếu cả nhóm cùng test, mỗi người nên dùng key riêng.
- Groq free giới hạn 1.000 token trả lời/phút, **không đủ cho bước đọc ảnh** (1 hợp đồng cần ~2.000–2.500), chỉ dùng cho `TEXT_LLM`.

---

## Kiểm thử

```bash
make test             # hoặc: cd backend && uv run pytest
make lint             # ruff check + format
make imports          # kiểm tra quy tắc phụ thuộc giữa các module (import-linter)
cd frontend && npm run build   # kiểm tra kiểu TypeScript + build frontend
```

Test backend không gọi LLM thật (dùng client giả lập), chạy offline được.

Sau khi đổi API backend, sinh lại type cho frontend (cần backend đang chạy): `make types`.

---

## Xử lý sự cố

| Hiện tượng | Nguyên nhân / cách xử lý |
|---|---|
| `make: command not found` | Windows không có `make` — dùng các lệnh thay thế ghi cạnh mỗi bước |
| `ModuleNotFoundError: No module named ...` | Chưa cài thư viện hoặc quên `activate` venv — chạy `.venv\Scripts\activate` rồi `pip install -r requirements.txt` (hoặc `uv sync` trong `backend/`) |
| `'.venv\Scripts\activate' is not recognized` / bị chặn chạy script | PowerShell chặn script: chạy `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` một lần, hoặc dùng Command Prompt (`cmd`) |
| Frontend báo lỗi kết nối / 502 | Backend chưa chạy hoặc không ở cổng 8000 |
| `VISION_NOT_CONFIGURED` | Thiếu key cho mọi model trong `VISION_LLM` — điền `GEMINI_API_KEY` |
| `LLM_AUTH_ERROR` | Key sai hoặc đã bị thu hồi |
| `LLM_RATE_LIMITED` / `LLM_ALL_PROVIDERS_FAILED` | Hết hạn mức miễn phí ở mọi bên — chờ vài phút, hoặc thêm key bên khác |
| `LLM_BAD_REQUEST` | Tên model sai hoặc đã bị gỡ — chạy `python scripts/list_models.py` để chọn model khác |
| `EXTRACTION_FIXTURE_NOT_FOUND` | Đang ở chế độ giả lập nhưng tải ảnh không phải ảnh mẫu — đặt `EXTRACTION_MODE=real` |
| `EXTRACTION_SCHEMA_INVALID` | Model trả dữ liệu không hợp lệ 2 lần liền — thử lại, hoặc đưa model khác lên đầu `VISION_LLM` |
| Báo cáo ra "Chưa đủ thông tin" | Bước phân tích điều khoản lỗi hoặc quá thời gian — xem log backend, tăng `CLAUSE_TIMEOUT_S` |
| Sửa `.env` nhưng không có tác dụng | Khởi động lại backend (biến môi trường chỉ đọc lúc khởi động) |

Log backend in dạng JSON ở terminal 1, ghi rõ mã lỗi và nhà cung cấp LLM đang dùng (không ghi key hay nội dung hợp đồng).

---

## Cấu trúc thư mục

```
backend/
  app/
    api/            route HTTP, chuyển lỗi sang thông điệp tiếng Việt
    contracts/      Pydantic model dữ liệu chuyển giữa các module
    modules/        9 module của pipeline (ingest, extraction, classify, confirm,
                    rule_engine, clause_analysis, aggregate, explain, output_guard)
    pipeline/       điều phối thứ tự module, phiên làm việc, dựng LLM client
    platform/       hạ tầng dùng chung: llm/ (client, chuyển bên), knowledge/,
                    storage/ (phiên tạm), observability/ (log)
    config.py       đọc cấu hình từ biến môi trường
    main.py         điểm vào FastAPI
  tests/            test + 12 case hợp đồng mẫu có đáp án (tests/fixtures/cases)
frontend/
  src/
    screens/        HomeScreen, UploadScreen, ConfirmScreen, ReportScreen
    components/     thành phần giao diện dùng chung
    api/            client gọi backend + type sinh từ OpenAPI
    i18n/, content/ chữ hiển thị tiếng Việt
knowledge/          kho luật, danh mục bẫy, quy tắc, template câu chữ, glossary
evaluation/         bộ dữ liệu và script đo độ chính xác
scripts/            check_llm.py, list_models.py, script sinh dữ liệu/type
docs/               tài liệu thiết kế (xem bên dưới)
.env.example        mẫu cấu hình — copy thành .env
requirements.txt    thư viện Python (pip install -r requirements.txt)
Makefile            lệnh tắt: install, dev-backend, dev-frontend, test, llm-check…
```

---

## Tài liệu

| File | Nội dung |
|---|---|
| [`docs/ConstractVerify_Rule.md`](docs/ConstractVerify_Rule.md) | Mô tả bài toán và yêu cầu |
| [`docs/ConstractVerify_Kien_truc_va_cau_truc_repo.md`](docs/ConstractVerify_Kien_truc_va_cau_truc_repo.md) | Kiến trúc module, cấu trúc repo, quy tắc phụ thuộc |
| [`docs/ConstractVerify_Data_Contracts.md`](docs/ConstractVerify_Data_Contracts.md) | Schema dữ liệu giữa các module và enum (nguồn sự thật duy nhất) |
| [`docs/Design.md`](docs/Design.md) | Thiết kế giao diện và trải nghiệm |
| [`docs/ConstractVerify_Phan_cong.md`](docs/ConstractVerify_Phan_cong.md) | Phân công, quy ước nhóm |
| [`docs/ConstractVerify_Review_Data_Contracts.md`](docs/ConstractVerify_Review_Data_Contracts.md) | Bản review data contracts |
| [`docs/Hung/`](docs/Hung/) | Phần intake (ingest, extraction): bàn giao, thay đổi thiết kế, kiểm chứng |
| [`docs/Loc/`](docs/Loc/) | Phần phân tích: review |
| [`docs/decisions/`](docs/decisions/) | ADR (bản ghi quyết định kiến trúc) |
| [`knowledge/README.md`](knowledge/README.md) | Cấu trúc kho tri thức và nguồn luật |

## Vision + XAI theo trang (tùy chọn)

Nhánh `vision_pages` đọc ảnh qua API, không chạy OCR local. Xem [hướng dẫn và giới hạn](docs/Hung/VISION_XAI_PAGES.md). Kiểm tra offline: `backend\.venv\Scripts\python.exe scripts\check_vision_pages.py`; thêm `--live` chỉ khi muốn gọi probe ảnh nhỏ (có thể tiêu thụ quota/phí). Cài pip không OCR: `python -m pip install -r requirements-vision.txt`. Không đổi .env đang dùng trước khi kiểm tra model hỗ trợ ảnh.


## Giao diện workspace (02/12/2026)

Màn tải lên hai cột và báo cáo dạng ô chủ đề dùng tông nâu–trắng ngà–đen. Tiến độ thể hiện giai đoạn đã nhận callback; màn xác nhận có chỉ dẫn tới mục còn thiếu và giữ dữ liệu khi kiểm tra lại sau lỗi. Xem [báo cáo UI/UX và hướng dẫn kiểm thử](docs/Hung/BAO_CAO_UI_UX_2026-12-02.md). Chạy `npm.cmd test` và `npm.cmd run build` trong `frontend/`; bộ kiểm tra trình duyệt dùng fixture, không gọi AI thật.


## Cập nhật sau review Vision PR #11

Không cần OCR local. Mặc định compact đọc ảnh trực tiếp; vision_pages hỗ trợ PDF text, đọc song song giới hạn, cache từng phiên và facts qua TEXT_LLM. Xem [báo cáo sửa và giới hạn nghiệm thu](docs/Hung/BAO_CAO_VISION_HARDENING_2026-12-02.md) và [cấu hình Vision](docs/Hung/VISION_XAI_PAGES.md). Không dùng hướng dẫn prepare_ocr cũ. Ghi replay chỉ dành dữ liệu giả lập có cờ REPLAY_SYNTHETIC_ONLY riêng.
