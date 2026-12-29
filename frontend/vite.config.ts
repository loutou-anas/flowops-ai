import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";

const target = process.env.FLOWOPS_API_TARGET || "http://api:8000";
export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    host: "0.0.0.0",
    port: 5173,
    strictPort: true,
    allowedHosts: ["frontend"],
    proxy: Object.fromEntries(["/api", "/health", "/ready"].map((path) => [path, { target, changeOrigin: true }])),
  },
});
