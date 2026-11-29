import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// En desarrollo, Vite reenvía /api y /media al backend de Django (puerto 8000).
// Así no hay problemas de CORS y el código usa rutas relativas igual que en producción.
// Las pruebas automáticas (carpeta pruebas/) apuntan a otro backend con VITE_BACKEND.
const BACKEND = process.env.VITE_BACKEND || "http://localhost:8000";

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      "/api": { target: BACKEND, changeOrigin: false },
      "/media": { target: BACKEND, changeOrigin: false },
      "/django-admin": { target: BACKEND, changeOrigin: false },
      "/static": { target: BACKEND, changeOrigin: false },
      "/seo": { target: BACKEND, changeOrigin: false },
      "/sitemap.xml": { target: BACKEND, changeOrigin: false },
      "/robots.txt": { target: BACKEND, changeOrigin: false },
    },
  },
});
