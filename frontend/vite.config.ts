import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// Chạy trên localhost (web app desktop, tải tệp lên; không cần mở cho điện thoại qua LAN).
// Proxy /api tránh CORS (Phan_cong.md §6.3).
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: { "/api": "http://localhost:8000" },
  },
});
