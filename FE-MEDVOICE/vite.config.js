import { defineConfig, loadEnv } from "vite";
import vue from "@vitejs/plugin-vue";

// Hasil build ke frontend/dist, dilayani nginx (Dockerfile + docker-compose.yml di folder ini) yang mem-proxy /v1
// ke engine API (API_UPSTREAM di .env). Frontend di-deploy terpisah dari backend.
// Dev: `npm run dev` + engine di API_HOST_PORT backend (backend/scripts/run-local.ps1 atau docker compose).
// Port dev dan alamat engine dibaca dari frontend/.env (DEV_PORT, DEV_API_UPSTREAM) agar bisa diubah bila bentrok.
// Link publik (..\share.ps1): DEV_PUBLIC_HOSTS berisi host terowongan (mis. .trycloudflare.com). Host itu diizinkan
// Vite, dan header Host dipertahankan ke BE supaya permintaan terlihat same-origin bagi pemeriksaan origin
// (middleware Authenticate dan WebSocket live).
export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), "");
  const publicHosts = (env.DEV_PUBLIC_HOSTS || "").split(",").map((h) => h.trim()).filter(Boolean);
  return {
    base: "/ui/",
    plugins: [vue()],
    build: { outDir: "dist", emptyOutDir: true, sourcemap: false },
    server: {
      port: Number(env.DEV_PORT || 5173),
      allowedHosts: publicHosts.length ? publicHosts : undefined,
      proxy: {
        // backend (medvoice-server) memakai prefix /api/v1; frontend memanggil /v1
        "/v1": { target: env.DEV_API_UPSTREAM || "http://localhost:8090", changeOrigin: !publicHosts.length, ws: true, rewrite: (p) => p.replace(/^\/v1/, "/api/v1") },
      },
    },
  };
});
