# Deploy lên https://constractverify.online (AWS Lightsail + Docker)

Kiến trúc: **1 máy chủ Ubuntu** chạy 3 container bằng Docker Compose.

```
Trình duyệt ──HTTPS──▶ web (Caddy: HTTPS tự động, file tĩnh React, proxy /api)
                          └──▶ backend (FastAPI, 1 worker) ──▶ db (Postgres 16)
```

- Frontend gọi `/api` cùng tên miền → không cần CORS, cookie đăng nhập hoạt động sẵn.
- Backend chạy **đúng 1 worker** vì phiên phân tích nằm trong RAM. Đừng tăng `--workers`.
- Chứng chỉ HTTPS (Let's Encrypt) do Caddy tự xin và tự gia hạn.

Không cần cài Linux trên máy mình: mọi thao tác trên máy chủ làm qua SSH.

Chi phí: Lightsail gói **2 GB RAM khoảng 12 USD/tháng** (đã gồm IP tĩnh và 3 TB băng thông).
100 USD credit dùng được khoảng 8 tháng.

---

## Bước 0 — Chuẩn bị (5 phút)

1. **Kiểm tra credit có áp dụng cho Lightsail:** AWS Console → *Billing and Cost Management* →
   *Credits* → xem cột *Applicable products*. Nếu Lightsail không có trong danh sách, dùng EC2
   `t3.small` + Elastic IP thay thế (các bước sau giống hệt, chỉ khác chỗ tạo máy).
2. **Đặt cảnh báo chi phí:** *Billing* → *Budgets* → *Create budget* → *Monthly cost budget*,
   ngưỡng 15 USD, nhập email.
3. Chuẩn bị sẵn: `GEMINI_API_KEY`, (tuỳ chọn) `FOSTA_API_KEY`, Google OAuth Client ID/Secret.

## Bước 1 — Tạo máy chủ Lightsail

1. Vào https://lightsail.aws.amazon.com → **Create instance**.
2. Region: **Singapore (ap-southeast-1)**, gần Việt Nam nhất.
3. Platform **Linux/Unix** → Blueprint **OS Only → Ubuntu 24.04 LTS**.
4. Plan: **2 GB RAM, 2 vCPU** (khoảng 12 USD). Gói 1 GB dễ hết RAM khi build.
5. Tên: `constractverify` → **Create instance**.
6. **Networking** → **Create static IP** → gắn vào instance. Ghi lại IP này (ví dụ `13.250.x.x`).
7. Vẫn ở tab **Networking** → *IPv4 Firewall* → **Add rule**: `HTTPS` (TCP 443).
   Mặc định đã có SSH (22) và HTTP (80). Có thể giới hạn SSH theo IP nhà mình cho an toàn.

## Bước 2 — Trỏ tên miền ở tenten.vn

1. Đăng nhập https://tenten.vn → *Quản lý tên miền* → `constractverify.online` → **Quản lý DNS / Cấu hình bản ghi**.
2. **Xóa** các bản ghi A/CNAME mặc định đang dùng cho `@` và `www` (trang parking).
3. Thêm 2 bản ghi:

   | Loại | Tên (Host) | Giá trị | TTL |
   |---|---|---|---|
   | A | `@` | IP tĩnh ở bước 1 | 300 |
   | A | `www` | IP tĩnh ở bước 1 | 300 |

4. Kiểm tra trên máy Windows (PowerShell), đợi 5–30 phút cho đến khi ra đúng IP:
   ```powershell
   nslookup constractverify.online 8.8.8.8
   nslookup www.constractverify.online 8.8.8.8
   ```

**Phải trỏ DNS xong mới chạy bước 5**, nếu không Caddy không xin được chứng chỉ HTTPS.

## Bước 3 — Cài đặt máy chủ

Mở SSH: trên trang instance bấm **Connect using SSH** (mở terminal ngay trong trình duyệt).
Hoặc từ PowerShell: tải *default key* ở *Account → SSH keys*, rồi
`ssh -i C:\đường\dẫn\key.pem ubuntu@<IP>`.

Repo đang để **private**, nên máy chủ cần một *deploy key* chỉ có quyền đọc:

```bash
ssh-keygen -t ed25519 -N "" -f ~/.ssh/id_ed25519 -C "constractverify-server"
cat ~/.ssh/id_ed25519.pub
```

Copy dòng in ra → GitHub repo **Settings → Deploy keys → Add deploy key** (không tick *Allow write access*).

```bash
git clone git@github.com:Xloc15/ConstractVerify.git
cd ConstractVerify
sudo sh deploy/server-setup.sh     # cài Docker, swap 2 GB, tự cập nhật bảo mật
exit                               # đăng xuất rồi SSH lại để nhận quyền docker
```

## Bước 4 — Tạo file cấu hình `.env.production`

SSH lại rồi chạy:

```bash
cd ConstractVerify
cp deploy/.env.production.example .env.production

# Sinh các giá trị bí mật:
echo "POSTGRES_PASSWORD=$(openssl rand -hex 24)"
docker run --rm python:3.12-slim sh -c "pip -q install cryptography 2>/dev/null && python -c 'from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())'"

nano .env.production
```

Điền: `ACME_EMAIL`, `POSTGRES_PASSWORD`, `HISTORY_ENCRYPTION_KEY`, `GEMINI_API_KEY`,
`FOSTA_API_KEY` (nếu có), `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`.
Lưu bằng `Ctrl+O`, Enter, thoát bằng `Ctrl+X`.

> ⚠️ Sao lưu `HISTORY_ENCRYPTION_KEY` và `POSTGRES_PASSWORD` vào trình quản lý mật khẩu.
> Mất `HISTORY_ENCRYPTION_KEY` thì không đọc lại được lịch sử đã lưu.

## Bước 5 — Chạy

```bash
sh deploy/deploy.sh
```

Lần đầu mất khoảng 5–10 phút để build. Kiểm tra:

```bash
docker compose --env-file .env.production -f docker-compose.prod.yml ps     # 3 container "Up"/"healthy"
docker compose --env-file .env.production -f docker-compose.prod.yml logs -f web backend
curl https://constractverify.online/api/health                              # {"status":"ok","env":"prod"}
```

Mở https://constractverify.online trên trình duyệt.

## Bước 6 — Đăng nhập Google cho tên miền thật

Google Cloud Console → *Google Auth Platform* → **Clients** → OAuth client đang dùng:

- *Authorized JavaScript origins* thêm `https://constractverify.online`
- *Authorized redirect URIs* thêm `https://constractverify.online/api/auth/google/callback`

**Branding**: thêm `constractverify.online` vào *Authorized domains*, điền link trang chủ.
**Audience** → **Publish app** để mọi tài khoản Google đều đăng nhập được (scope chỉ
`openid email profile` nên Google không cần duyệt). Giữ nguyên các URI `localhost` để nhóm
vẫn chạy dev được.

`GOOGLE_REDIRECT_URI` đã được `docker-compose.prod.yml` tự đặt theo `DOMAIN`.

## Bước 7 — Sao lưu tự động

```bash
crontab -e
# thêm dòng:
0 3 * * * sh /home/ubuntu/ConstractVerify/deploy/backup.sh
```

Lệnh này sao lưu Postgres mỗi ngày lúc 3 giờ sáng (giờ UTC) vào `~/backups`, giữ 14 bản.
Nên bật thêm **Lightsail → Snapshots → Automatic snapshots** để chụp lại toàn bộ máy mỗi ngày.

---

## Cập nhật phiên bản mới

Merge code vào `main` trên GitHub, rồi trên máy chủ chạy:

```bash
cd ~/ConstractVerify && sh deploy/deploy.sh
```

Migration CSDL chạy tự động khi backend khởi động.

## Thử trên máy mình trước khi deploy (tuỳ chọn, cần Docker Desktop)

Tạo `.env.production` ở thư mục gốc với `DOMAIN=localhost`, `ACME_EMAIL=test@example.com`,
`POSTGRES_PASSWORD=...`, `HISTORY_ENCRYPTION_KEY=...`, `LLM_PROVIDER=fake`,
`EXTRACTION_MODE=fixture`, rồi:

```powershell
docker compose -p cvtest --env-file .env.production -f docker-compose.prod.yml up -d --build
# mở https://localhost (bỏ qua cảnh báo chứng chỉ tự ký)
docker compose -p cvtest --env-file .env.production -f docker-compose.prod.yml down -v
```

## Xử lý sự cố

| Hiện tượng | Cách xử lý |
|---|---|
| Trình duyệt báo lỗi chứng chỉ / `ERR_SSL_PROTOCOL_ERROR` | DNS chưa trỏ đúng hoặc chưa mở cổng 443. Xem `logs web`, sửa xong chạy `docker compose ... restart web` |
| `502 Bad Gateway` | Backend chưa khởi động xong hoặc bị lỗi: `logs backend`. Thường do thiếu `HISTORY_ENCRYPTION_KEY` hoặc sai key LLM |
| Google báo `redirect_uri_mismatch` | Chưa làm bước 6, hoặc mở bằng `www.` (đã tự chuyển về tên miền chính) |
| Build bị `Killed` | Thiếu RAM: kiểm tra swap bằng `free -h` (server-setup.sh tạo 2 GB) |
| Hết dung lượng ổ đĩa | `docker system prune -af` (không xóa volume dữ liệu) |

## Lưu ý bảo mật và quyền riêng tư

- Không mở cổng Postgres ra Internet (compose hiện không mở). Chỉ có 80/443/22.
- Gemini **gói miễn phí** có thể dùng dữ liệu gửi lên để cải thiện model. Hợp đồng của người
  dùng thật chứa thông tin cá nhân, nên bật billing cho Gemini API (gói trả phí không dùng dữ
  liệu để huấn luyện) và cập nhật chính sách quyền riêng tư cho phù hợp.
- `AUTH_DEV_LOGIN` luôn tắt khi chạy thật; `/api/dev/*` chỉ có khi `APP_ENV=dev`.
