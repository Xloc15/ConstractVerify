#!/bin/sh
# Sao lưu CSDL ra ~/backups (giữ 14 bản). Đặt lịch hằng ngày:
#   crontab -e   →   0 3 * * * sh /home/ubuntu/ConstractVerify/deploy/backup.sh
# Bản sao lưu đã mã hóa nội dung lịch sử; cần HISTORY_ENCRYPTION_KEY mới đọc được.
set -eu
cd "$(dirname "$0")/.."
mkdir -p "$HOME/backups"
docker compose --env-file .env.production -f docker-compose.prod.yml exec -T db \
    pg_dump -U constractverify constractverify | gzip > "$HOME/backups/db-$(date +%F).sql.gz"
ls -1t "$HOME/backups"/db-*.sql.gz | tail -n +15 | xargs -r rm --
