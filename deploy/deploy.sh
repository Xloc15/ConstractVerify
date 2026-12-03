#!/bin/sh
# Cập nhật bản mới nhất từ GitHub và khởi động lại. Chạy ở thư mục repo trên máy chủ:
#   sh deploy/deploy.sh
set -eu
cd "$(dirname "$0")/.."

[ -f .env.production ] || { echo "Thiếu .env.production (xem deploy/.env.production.example)"; exit 1; }

git pull --ff-only
docker compose --env-file .env.production -f docker-compose.prod.yml up -d --build
docker image prune -f
docker compose --env-file .env.production -f docker-compose.prod.yml ps
