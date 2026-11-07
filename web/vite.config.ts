import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

// En desarrollo, /api va a la API de Forja (`uv run forja web`).
const API = process.env.FORJA_API ?? "http://127.0.0.1:8765";

export default defineConfig({
  plugins: [react()],
  // elkjs (la autodisposición) es un solo bloque de 1,4 MB que se carga bajo demanda.
  build: { chunkSizeWarningLimit: 1500 },
  server: {
    port: 5173,
    proxy: {
      "/api": { target: API, changeOrigin: true },
    },
  },
  // `npm run preview` también habla con la API: las pruebas de Playwright de punta a punta
  // arrancan una sobre un almacén sintético (`scripts/e2e_api.py`) y la dan en FORJA_API.
  preview: {
    proxy: {
      "/api": { target: API, changeOrigin: true },
    },
  },
  test: {
    environment: "jsdom",
    setupFiles: ["./src/test/preparar.ts"],
    include: ["src/**/*.test.{ts,tsx}"],
  },
});
