#!/usr/bin/env sh
# Sinh type TypeScript từ OpenAPI của backend (backend phải đang chạy ở cổng 8000).
set -e
cd "$(dirname "$0")/../frontend"
npm run gen:types
