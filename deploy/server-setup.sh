#!/bin/sh
# Chạy MỘT LẦN trên máy chủ Ubuntu mới:  sudo sh deploy/server-setup.sh
# Cài Docker, tạo 2 GB swap (build frontend cần RAM), bật tự cập nhật bảo mật.
set -eu

if ! command -v docker >/dev/null 2>&1; then
    curl -fsSL https://get.docker.com | sh
fi
usermod -aG docker "${SUDO_USER:-ubuntu}" || true

if ! swapon --show | grep -q /swapfile; then
    fallocate -l 2G /swapfile
    chmod 600 /swapfile
    mkswap /swapfile
    swapon /swapfile
    echo '/swapfile none swap sw 0 0' >> /etc/fstab
fi

apt-get update
apt-get install -y unattended-upgrades
dpkg-reconfigure -f noninteractive unattended-upgrades

echo "Xong. Đăng xuất rồi SSH lại để dùng lệnh docker không cần sudo."
