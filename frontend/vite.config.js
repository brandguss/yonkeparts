import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// En desarrollo, Vite reenvía /api y /media al backend de Django (puerto 8000).
// Así no hay problemas de CORS y el código usa rutas relativas igual que en producción.
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      "/api": { target: "http://localhost:8000", changeOrigin: false },
      "/media": { target: "http://localhost:8000", changeOrigin: false },
      "/django-admin": { target: "http://localhost:8000", changeOrigin: false },
      "/static": { target: "http://localhost:8000", changeOrigin: false },
      "/seo": { target: "http://localhost:8000", changeOrigin: false },
      "/sitemap.xml": { target: "http://localhost:8000", changeOrigin: false },
      "/robots.txt": { target: "http://localhost:8000", changeOrigin: false },
    },
  },
});
