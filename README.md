# ConstractVerify (CVfy)

Trợ lý AI đọc và phân tích **hợp đồng vay** và **hợp đồng thuê nhà ở** trước khi ký. Người dùng tải ảnh hoặc PDF hợp đồng lên web app, hệ thống:

1. **Đọc hợp đồng** và trích số liệu có trích dẫn nguyên văn: với hợp đồng vay là dòng tiền thật (gốc, tiền thực nhận, lịch trả, các khoản phí); với hợp đồng thuê là tiền thuê, tiền cọc, thời hạn, số ngày báo trước, điều kiện mất cọc.
2. **Tính toán bằng code**: lãi suất thực của khoản vay (kể cả phần lãi ngụy trang thành "phí hồ sơ", khấu trừ trước giải ngân); cọc bằng mấy tháng tiền thuê, tiền cần có khi nhận nhà.
3. **Đối chiếu quy định pháp luật** và chỉ ra điều khoản bất lợi hoặc dấu hiệu lừa đảo, kèm căn cứ.
4. **Giải thích dễ hiểu**, có câu hỏi nên hỏi lại bên kia, và **trợ lý hỏi đáp** trả lời riêng về hợp đồng đó.

> Kẻ cho vay có thể đổi *tên gọi* khoản tiền, nhưng không giấu được *dòng tiền thật*.

Dự án cho MoMo Challenge — chủ đề **Chống lừa đảo** (chính), **Trợ lý AI** (phụ).

> ⚠️ ConstractVerify là **công cụ cảnh báo sớm**, không thay thế luật sư hay cơ quan có thẩm quyền.

---

## Bắt đầu nhanh

Cần cài sẵn: **Python 3.12+** và **Node.js 20+**. Chạy các lệnh dưới đây ở thư mục gốc repo.

**Bước 1 — Cài thư viện** (lần đầu, và mỗi khi `requirements.txt` đổi)

```bash
python -m venv .venv
.venv\Scripts\activate            # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
cd frontend && npm install && cd ..
```

**Bước 2 — Tạo file cấu hình và dán API key** (lần đầu)

```bash
copy .env.example .env            # macOS/Linux: cp .env.example .env
```

Mở `.env`, dán key vào `GEMINI_API_KEY=` (bắt buộc, lấy miễn phí tại [aistudio.google.com](https://aistudio.google.com/apikey)).
`FOSTA_API_KEY` là tùy chọn (dịch vụ dự phòng cuối, chậm). Model và cách đọc hợp đồng đã chọn sẵn, không cần sửa.
**Không cần dựng cơ sở dữ liệu** — xem [Tài khoản và lịch sử](#5-tài-khoản-và-lịch-sử-không-bắt-buộc).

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

**Bước 4 — Mở trình duyệt** tại **http://localhost:5173**, chọn loại hợp đồng, tải lên và xem báo cáo.
Chưa có hợp đồng vay? Dùng ảnh mẫu trong `backend/tests/fixtures/cases/*/images/`.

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
  - [5. Tài khoản và lịch sử](#5-tài-khoản-và-lịch-sử-không-bắt-buộc)
- [Chạy không cần API key (chế độ giả lập)](#chạy-không-cần-api-key-chế-độ-giả-lập)
- [Quản lý LLM](#quản-lý-llm)
- [Kiểm thử](#kiểm-thử)
- [Xử lý sự cố](#xử-lý-sự-cố)
- [Cấu trúc thư mục](#cấu-trúc-thư-mục)
- [Tài liệu](#tài-liệu)

---

## Cách hệ thống hoạt động

Người dùng đi qua 3 màn hình: **Tải lên → Kiểm tra số liệu → Kết quả**. Phía sau là pipeline các module:

```
Tải ảnh/PDF ──► 0. ingest          kiểm tra, chuẩn hoá ảnh, đọc lớp chữ PDF            (code)
                1. extraction      đọc trang: PDF có chữ → dùng chữ; ảnh → AI đọc       (VISION_LLM)
                                   rồi trích số liệu + câu trích nguyên văn             (TEXT_LLM)
                2. classify        loại bên cho vay, phạm vi luật áp dụng               (code)
                      │
                      ├──────────► 4b. clause_analysis  rà soát điều khoản bất lợi      (TEXT_LLM + kho luật)
                      ▼                                  chạy nền song song
Màn Kiểm tra ─► 3. confirm         người dùng đối chiếu / sửa số liệu                  (code)
                4a. rule_engine    tính lãi suất thực, so ngưỡng luật                  (code thuần)
                5. aggregate       gộp kết quả, kiểm chứng từng phát hiện              (code)
                6. explain         lời giải thích từ template                          (code; LLM tuỳ chọn)
                7. output_guard    kiểm tra lần cuối mọi con số trước khi hiển thị     (code)
                      ▼
                 Màn Kết quả ──► chat: trợ lý hỏi đáp theo hợp đồng                     (TEXT_LLM, code kiểm nguồn/số)
```

Hợp đồng thuê nhà ở dùng chung bước đọc trang, màn Kết quả, chatbot và lịch sử; phần trích số liệu,
quy tắc và bẫy điều khoản nằm trong module `rental` (thiết kế: [ADR 0005](docs/decisions/0005-rental-contract-plugin.md)).

**Nguyên tắc:** cái gì đo đếm được thì code làm. LLM chỉ đọc, phân loại và diễn đạt; LLM chỉ ra dòng nguồn, còn câu trích do code cắt nguyên văn từ hợp đồng. Mọi con số và trích dẫn pháp luật hiển thị cho người dùng đều truy ngược được về code hoặc kho luật trong `knowledge/`. Chi tiết: [`docs/ConstractVerify_Kien_truc_va_cau_truc_repo.md`](docs/ConstractVerify_Kien_truc_va_cau_truc_repo.md).

---

## Công nghệ

| Phần | Công nghệ |
|---|---|
| Backend | Python ≥ 3.12, FastAPI, Pydantic, PyMuPDF, OpenCV, OpenAI SDK |
| Frontend | React 18, TypeScript, Vite, React Router |
| LLM | Gemini (mặc định), Fosta và các bên tương thích OpenAI; tự thử lại khi quá tải và chuyển bên dự phòng |
| Lưu trữ | Phiên tạm trong RAM (30 phút); lịch sử: SQLAlchemy + Alembic, SQLite khi dev / Postgres khi chạy thật, nội dung mã hoá |
| Đăng nhập | Google OAuth (không lưu mật khẩu); đăng nhập thử khi dev |
| Tri thức | Kho luật, danh mục bẫy, template câu chữ trong `knowledge/` (YAML/JSON) |

---

## Chạy web app

### Yêu cầu

- **Python ≥ 3.12** — [python.org](https://www.python.org/downloads/)
- **Node.js ≥ 20** — [nodejs.org](https://nodejs.org/)
- **uv** (tuỳ chọn, quản lý thư viện Python) — [docs.astral.sh/uv](https://docs.astral.sh/uv/)
- **make** (tuỳ chọn; Windows thường không có, xem lệnh thay thế bên dưới)
- Một **API key Gemini** (miễn phí tại [aistudio.google.com](https://aistudio.google.com/apikey)). Không cần cài cơ sở dữ liệu.

### 1. Cài đặt

```bash
git clone <địa chỉ repo>
cd ConstractVerify
```

**Cách A — chỉ dùng pip** (giống [Bắt đầu nhanh](#bắt-đầu-nhanh)):

```bash
python -m venv .venv
.venv\Scripts\activate            # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
cd frontend && npm install
```

**Cách B — có `uv` và `make`:**

```bash
make install          # cài thư viện backend (uv sync) và frontend (npm install)
```

Windows không có `make`: `cd backend` → `uv sync`, rồi `cd ..\frontend` → `npm install`.
Khi dùng uv, thay `python -m <lệnh>` ở các bước sau bằng `uv run <lệnh>`.

> `requirements.txt` ở gốc repo liệt kê cùng thư viện với `backend/pyproject.toml`. Khi thêm thư viện mới, cập nhật cả hai file (và `uv lock`).

### 2. Cấu hình API key

```bash
cp .env.example .env          # Windows: copy .env.example .env
```

Mở `.env`, **chỉ cần dán key ở BƯỚC 1**, phần còn lại đã chọn sẵn theo số đo chạy thật:

```ini
# BƯỚC 1 — ĐIỀN API KEY (có key bên nào điền bên đó, để trống bên không dùng)
GEMINI_API_KEY=AIza...        # bắt buộc
FOSTA_API_KEY=                # tùy chọn: dự phòng cuối khi Gemini quá tải (chậm 100–140 giây/lượt)
```

Cấu hình mặc định: `EXTRACTION_TRANSPORT=vision_pages`, Gemini đứng đầu `VISION_LLM` và `TEXT_LLM`,
Fosta dự phòng cuối. Bên nào không có key sẽ tự bị bỏ qua. Lý do chọn và số đo: chú thích trong `.env.example`.

> `.env` đã nằm trong `.gitignore` — **không bao giờ commit key**, và không dán key vào `.env.example`.

Kiểm tra key trước khi chạy:

```bash
python scripts/list_models.py   # liệt kê model key dùng được (không tốn lượt gọi)
python scripts/check_llm.py     # gọi thử từng model trong chuỗi (tốn vài request)
```

### 3. Chạy backend và frontend

Mở **2 cửa sổ terminal** ở thư mục gốc repo.

**Terminal 1 — backend** (API tại http://localhost:8000):

```bash
cd backend
python -m uvicorn app.main:app --reload --port 8000 --env-file ../.env
# hoặc: make dev-backend · Windows: scripts\run_backend.ps1 (dùng backend/.venv)
```

Chờ dòng `Application startup complete`, kiểm tra http://localhost:8000/api/health trả `{"status":"ok"}`.
Log khởi động cho biết cấu hình đang dùng: `LLM vision theo thứ tự: gemini:...`, `Extraction transport: vision_pages`.

**Terminal 2 — frontend** (giao diện tại http://localhost:5173):

```bash
cd frontend
npm run dev           # hoặc: make dev-frontend
```

Frontend chuyển mọi request `/api/*` sang backend cổng 8000, nên **phải chạy backend trước**.
Sửa `.env` thì phải khởi động lại backend (chỉ đọc `.env` lúc khởi động).

### 4. Dùng thử

1. Mở **http://localhost:5173**, bấm **Bắt đầu kiểm tra** để sang màn **Tải lên**.
2. Chọn ảnh (JPG, PNG, HEIC) hoặc PDF, tổng tối đa **10 trang / 10 MiB**, sắp đúng thứ tự trang.
3. Chọn **Loại hợp đồng**: *Hợp đồng vay tiền* (chọn thêm loại bên cho vay) hoặc *Hợp đồng thuê nhà ở*.
4. Trong lúc đọc, khung tiến độ cho biết hệ thống đang làm gì (đọc trang nào, dịch vụ AI nào, có chuyển dự phòng không). PDF có sẵn chữ thường xong trong 5–20 giây; ảnh chụp lâu hơn; nếu Gemini quá tải và phải dùng dự phòng có thể mất vài phút.
5. Ở màn **Kiểm tra số liệu**: đối chiếu từng giá trị với bản gốc bên trái. Tích xanh = có trong hợp đồng / đã xác nhận, cam = cần đối chiếu lại, xám = hợp đồng không ghi.
6. Xem **Kết quả**: kết luận, số liệu chính, các điểm cần chú ý kèm giải thích – trích dẫn – căn cứ, câu hỏi nên hỏi lại. Bấm bong bóng **Hỏi về hợp đồng này** ở góc phải để hỏi trợ lý. Bấm "Xóa dữ liệu phiên này" khi xong.

Dữ liệu phiên chỉ lưu tạm trên máy chạy backend và tự xoá sau 30 phút (trừ khi bạn chủ động lưu vào lịch sử).

#### Hợp đồng thuê nhà ở

Hệ thống đọc tiền thuê, tiền cọc, thời hạn, số ngày báo trước, điều kiện mất cọc..., rồi rà soát điều khoản theo
Luật Nhà ở 2023 và Bộ luật Dân sự 2015 (trích nguyên văn văn bản chính thức, chưa được người có chuyên môn luật duyệt,
nên mức cảnh báo được giới hạn). Cần dịch vụ AI thật; chế độ giả lập chưa có dữ liệu mẫu cho loại này.
Đặt cọc mua nhà đất: sắp hỗ trợ.

### 5. Tài khoản và lịch sử (không bắt buộc)

**Không cần cài hay dựng CSDL khi chạy ở máy dev.** Để trống `DATABASE_URL` thì backend tự dùng
SQLite tại `data/constractverify.db`, tự tạo bảng (migration Alembic) khi khởi động, và khi
`APP_ENV=dev` tự sinh khóa mã hóa `data/constractverify.key`. Thư mục `data/` đã gitignore, **không commit/không gửi đi**
(có `.db` + `.key` là đọc được lịch sử). Xóa thư mục này = xóa sạch tài khoản/lịch sử thử nghiệm.

- Đăng nhập thử không cần Google: đặt `AUTH_DEV_LOGIN=true` (chỉ hiệu lực khi `APP_ENV=dev`),
  bấm **Đăng nhập** ở góc trên → **Đăng nhập thử**.
- Lưu: cuối màn **Kết quả**, tick đồng ý → **Lưu vào lịch sử**. Xem lại ở `/history`;
  bản ghi tự xóa sau 90 ngày, không lưu ảnh. Trợ lý hỏi đáp dùng được trên bản ghi đã lưu.
- Chạy thật dùng Postgres: `DATABASE_URL=postgresql+psycopg://user:pass@host:5432/db` và
  `HISTORY_ENCRYPTION_KEY` (bắt buộc khi `APP_ENV` khác `dev`). Cùng bộ migration, không cần lệnh tay.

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
3. Khởi động lại backend, mở **http://localhost:5173**.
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

| Hiện tượng | Nguyên nhân |
|---|---|
| Không thấy nút **Tiếp tục với Google** | `.env` thiếu Client ID/Secret, hoặc chưa khởi động lại backend |
| Google báo `redirect_uri_mismatch` | Mở app không phải ở `http://localhost:5173`, hoặc `GOOGLE_REDIRECT_URI` không khớp Google Cloud |
| Google báo *Access blocked* / `access_denied` | App đang ở **Testing** và email chưa có trong **Test users** |
| App báo "Phiên đăng nhập đã hết hạn" | Mất quá 10 phút ở màn Google, hoặc bấm lại nút Back; đăng nhập lại |

Thiết kế và các điểm đã chốt: [ADR 0004](docs/decisions/0004-accounts-history-chat.md).

---

## Chạy không cần API key (chế độ giả lập)

Dùng khi phát triển giao diện hoặc demo không có mạng. Trong `.env`:

```ini
LLM_PROVIDER=fake
EXTRACTION_MODE=fixture
```

Ở chế độ này hệ thống **không gọi LLM**, mà trả kết quả soạn sẵn cho **hợp đồng vay**. Chỉ nhận đúng các ảnh mẫu trong `backend/tests/fixtures/cases/*/images/`; tải ảnh khác sẽ báo lỗi `EXTRACTION_FIXTURE_NOT_FOUND`. Hợp đồng thuê nhà và trợ lý hỏi đáp cần LLM thật.

---

## Quản lý LLM

Hai nhóm cấu hình trong `.env`, mỗi nhóm **tối đa 3 model** (nhiều hơn thì backend không khởi động, lỗi `LLM_CHAIN_TOO_LONG`):

| Biến | Dùng cho | Yêu cầu model |
|---|---|---|
| `VISION_LLM` | Đọc ảnh từng trang (PDF có lớp chữ hợp lệ thì không gọi) | Đọc được ảnh; liệt kê lại trong `VISION_IMAGE_MODELS` |
| `TEXT_LLM` | Trích số liệu từ văn bản, rà soát điều khoản, trợ lý hỏi đáp, hợp đồng thuê nhà | Xử lý chữ |

Mỗi biến là danh sách `bên:model` theo **thứ tự ưu tiên**:

- Bên đang **quá tải (502/503)**: chờ 3 giây rồi 8 giây và thử lại chính bên đó (lượt bị từ chối không tính token).
- **Hết lượt (429), sai key, mất kết nối, quá thời gian**: chuyển sang bên tiếp theo và tạm bỏ qua bên lỗi (2 phút với hết lượt, 1 giờ với key/model sai).
- `EXTRACTION_TRANSPORT`: `vision_pages` (mặc định, ít token nhất) · `compact` (gửi mọi ảnh trong một lượt) · `legacy`.

**Thêm nhà cung cấp mới:**

| Trường hợp | Cần làm |
|---|---|
| Bên có sẵn: `gemini`, `gemini_native`, `fosta`, `openrouter`, `mistral`, `anthropic`, `deepseek`, `openai`, `groq` | Thêm `<BÊN>_API_KEY=...` và mục `<bên>:<model>` vào chuỗi |
| Bên khác có API tương thích OpenAI | Thêm `<BÊN>_API_KEY=...` + `<BÊN>_BASE_URL=...` và mục vào chuỗi |
| Bên báo lỗi định dạng JSON | Thêm `<BÊN>_JSON_MODE=prompt` |
| Bên chậm (vd. Fosta) | Thêm `<BÊN>_TIMEOUT_S=...` cao hơn thời gian thật, tránh bị cắt giữa chừng mà vẫn tính token |
| Module đọc ảnh và xử lý chữ dùng key khác nhau của cùng một bên | Thêm tiền tố: `VISION_GEMINI_API_KEY=...`, `TEXT_GEMINI_API_KEY=...` |

**Lưu ý (số đo 02/12/2026):**
- Gemini flash-lite trả lời trong 1–10 giây nhưng hay quá tải giờ cao điểm; cả nhóm cùng test thì mỗi người nên dùng key riêng.
- **Groq miễn phí không dùng được**: giới hạn 8.000 token/phút, mọi prompt hiện tại (~7.000 token) đều bị từ chối (413).
- Token cho một hợp đồng 3 trang (đọc + rà soát): PDF có chữ ~17k, ảnh chụp ~22k; hợp đồng thuê nhà PDF ~5k.

---

## Kiểm thử

```bash
cd backend && python -m pytest          # hoặc: make test
cd backend && ruff check . && ruff format --check .   # hoặc: make lint
cd backend && lint-imports              # quy tắc phụ thuộc giữa các module (make imports)
cd frontend && npm test                 # test giao diện (Vitest)
cd frontend && npm run build            # kiểm tra kiểu TypeScript + build
```

Test không gọi LLM thật (client giả lập), không dùng CSDL thật (SQLite trong bộ nhớ), chạy offline được.

Sau khi đổi API backend, sinh lại type cho frontend (cần backend đang chạy): `make types`.

---

## Xử lý sự cố

| Hiện tượng | Nguyên nhân / cách xử lý |
|---|---|
| Backend không khởi động, `LLM_CHAIN_TOO_LONG` | `VISION_LLM` hoặc `TEXT_LLM` có hơn 3 model — bớt còn tối đa 3 |
| Backend không khởi động, `VISION_CAPABILITY_REQUIRED` | Dùng `vision_pages` nhưng `VISION_IMAGE_MODELS` không liệt kê đủ các mục của `VISION_LLM` |
| Backend không khởi động, `HISTORY_KEY_MISSING` | `APP_ENV` khác `dev` mà chưa đặt `HISTORY_ENCRYPTION_KEY` (cách tạo: `.env.example`) |
| `make: command not found` | Windows không có `make` — dùng lệnh thay thế ghi cạnh mỗi bước |
| `ModuleNotFoundError: No module named ...` | Chưa cài thư viện mới hoặc quên `activate` venv — chạy lại `pip install -r requirements.txt` |
| `'.venv\Scripts\activate' is not recognized` / bị chặn chạy script | PowerShell chặn script: chạy `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` một lần, hoặc dùng `cmd` |
| Frontend báo lỗi kết nối / 502 | Backend chưa chạy hoặc không ở cổng 8000 |
| Trang trắng sau khi kéo code mới / đổi branch | Dừng và chạy lại `npm run dev`, nhấn Ctrl+F5 |
| Đọc hợp đồng rất lâu, nhật ký báo "quá tải" / "chuyển dự phòng" | Gemini đang quá tải, hệ thống đang thử lại hoặc dùng Fosta — chờ, hoặc thử lại sau |
| `VISION_NOT_CONFIGURED` / `LLM_NOT_CONFIGURED` | Thiếu key cho mọi model trong `VISION_LLM` / `TEXT_LLM` — điền `GEMINI_API_KEY` |
| `LLM_AUTH_ERROR` | Key sai hoặc đã bị thu hồi |
| `LLM_RATE_LIMITED` / `LLM_ALL_PROVIDERS_FAILED` | Mọi bên đều hết hạn mức hoặc lỗi — chờ vài phút, hoặc thêm key bên khác |
| `LLM_BAD_REQUEST` | Tên model sai hoặc đã bị gỡ — chạy `python scripts/list_models.py` để chọn model khác |
| `EXTRACTION_FIXTURE_NOT_FOUND` | Đang ở chế độ giả lập nhưng tải ảnh không phải ảnh mẫu — đặt `EXTRACTION_MODE=real` |
| `EXTRACTION_SCHEMA_INVALID` | Dữ liệu AI trả về sai ở nhiều trường sau hai lượt — thử lại; nếu lặp lại, gửi kèm mã chẩn đoán trong thông báo |
| Báo cáo ghi phân tích điều khoản chưa hoàn tất | Bước rà soát lỗi hoặc quá thời gian — bấm "Thử lại phân tích điều khoản", hoặc tăng `CLAUSE_TIMEOUT_S` |
| Sửa `.env` nhưng không có tác dụng | Khởi động lại backend (biến môi trường chỉ đọc lúc khởi động) |

Log backend in dạng JSON ở terminal 1, ghi rõ mã lỗi, nhà cung cấp LLM, thời gian và token từng lượt gọi (không ghi key hay nội dung hợp đồng). Thời gian từng bước của một phiên: `GET /api/sessions/{id}/timings`.

---

## Cấu trúc thư mục

```
backend/
  app/
    api/            route HTTP (phiên, xác nhận, báo cáo, chat, đăng nhập, lịch sử, thuê nhà)
    contracts/      Pydantic model dữ liệu chuyển giữa các module
    modules/        ingest, extraction, classify, confirm, rule_engine, clause_analysis,
                    aggregate, explain, output_guard, chat, rental (hợp đồng thuê nhà)
    pipeline/       điều phối thứ tự module, phiên làm việc, dựng LLM client
    platform/       hạ tầng dùng chung: llm/ (client, chuyển bên, đo token), knowledge/,
                    storage/ (phiên tạm), db/ (CSDL lịch sử + migration), auth/ (Google),
                    observability/ (log)
    config.py       đọc cấu hình từ biến môi trường
    main.py         điểm vào FastAPI
  alembic.ini       migration CSDL (backend tự chạy khi khởi động)
  tests/            test + các case hợp đồng mẫu có đáp án (tests/fixtures/cases)
frontend/
  src/
    screens/        Home, Upload, Confirm (vay), RentalConfirm (thuê nhà), Report, History
    components/     giao diện dùng chung (báo cáo, chat, tiến độ, tài khoản…)
    api/            client gọi backend + type sinh từ OpenAPI
    i18n/, content/ chữ hiển thị tiếng Việt
  public/           logo, ảnh minh hoạ
knowledge/          kho luật (legal_chunks.jsonl), bẫy, quy tắc, template, glossary, rental/
evaluation/         bộ dữ liệu và script đo độ chính xác, thời gian
scripts/            check_llm.py, list_models.py, run_backend.ps1, script sinh dữ liệu/type
docs/               tài liệu thiết kế (xem bên dưới)
data/               (tự tạo khi chạy, gitignore) CSDL SQLite + khoá mã hoá lịch sử khi dev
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
| [`docs/ConstractVerify_Data_Contracts.md`](docs/ConstractVerify_Data_Contracts.md) | Schema dữ liệu giữa các module và enum |
| [`docs/Design.md`](docs/Design.md) | Thiết kế giao diện và trải nghiệm |
| [`docs/deploy.md`](docs/deploy.md) | Deploy lên https://constractverify.online (AWS Lightsail + Docker + Caddy) |
| [`docs/ConstractVerify_Phan_cong.md`](docs/ConstractVerify_Phan_cong.md) | Phân công, quy ước nhóm |
| [`docs/Loc/Problem.md`](docs/Loc/Problem.md) | Các vấn đề đã ghi nhận và trạng thái khắc phục |
| [`docs/decisions/`](docs/decisions/) | ADR: 0002 cổng kiểm duyệt pháp lý, 0004 tài khoản – lịch sử – chatbot, 0005 hợp đồng thuê nhà |
| [`docs/Hung/`](docs/Hung/) | Phần intake (đọc, xác nhận) và giao diện CVfy: báo cáo thay đổi, kiểm chứng |
| [`knowledge/README.md`](knowledge/README.md) | Cấu trúc kho tri thức và nguồn luật |
