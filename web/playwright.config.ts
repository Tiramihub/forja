import { defineConfig } from "@playwright/test";

export default defineConfig({
  testDir: "./e2e",
  // Las capturas de referencia no llevan el sistema operativo en el nombre:
  // se generan y se comprueban en Windows (también en la CI).
  snapshotPathTemplate: "{testDir}/capturas/{arg}{ext}",
  reporter: [["list"]],
  use: { baseURL: "http://127.0.0.1:4173", viewport: { width: 1280, height: 900 } },
  expect: { toHaveScreenshot: { maxDiffPixelRatio: 0.01, animations: "disabled" } },
  webServer: [
    {
      // La API de punta a punta: un almacén sintético nuevo en cada arranque (scripts/e2e_api.py).
      command: "uv run python scripts/e2e_api.py --puerto 8799",
      cwd: "..",
      url: "http://127.0.0.1:8799/api/estado",
      reuseExistingServer: false,
      timeout: 180_000,
    },
    {
      command: "npm run build && npm run preview -- --strictPort --host 127.0.0.1",
      url: "http://127.0.0.1:4173",
      env: { FORJA_API: "http://127.0.0.1:8799" },
      reuseExistingServer: false,
      timeout: 180_000,
    },
  ],
});
