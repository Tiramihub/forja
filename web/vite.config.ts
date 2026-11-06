import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

// En desarrollo, /api va a la API de Forja (`uv run forja web`).
export default defineConfig({
  plugins: [react()],
  // elkjs (la autodisposición) es un solo bloque de 1,4 MB que se carga bajo demanda.
  build: { chunkSizeWarningLimit: 1500 },
  server: {
    port: 5173,
    proxy: {
      "/api": { target: "http://127.0.0.1:8765", changeOrigin: true },
    },
  },
  test: {
    environment: "jsdom",
    setupFiles: ["./src/test/preparar.ts"],
    include: ["src/**/*.test.{ts,tsx}"],
  },
});
