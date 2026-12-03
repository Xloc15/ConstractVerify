# Frontend (build Vite) + Caddy: phục vụ file tĩnh, proxy /api sang backend, tự xin HTTPS.
# Build context = thư mục gốc repo:  docker build -f deploy/web.Dockerfile .
FROM node:20-alpine AS build
WORKDIR /app
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM caddy:2.8-alpine
COPY deploy/Caddyfile /etc/caddy/Caddyfile
COPY --from=build /app/dist /srv
