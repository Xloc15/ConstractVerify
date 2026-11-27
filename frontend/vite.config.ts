import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// host: true để điện thoại cùng Wi-Fi truy cập được; proxy /api tránh CORS (Phan_cong.md §6.3)
export default defineConfig({
  plugins: [react()],
  server: {
    host: true,
    port: 5173,
    proxy: { "/api": "http://localhost:8000" },
  },
});
