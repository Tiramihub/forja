import { defineConfig } from "@playwright/test";

export default defineConfig({
  testDir: "./e2e",
  // Las capturas de referencia no llevan el sistema operativo en el nombre:
  // se generan y se comprueban en Windows (también en la CI).
  snapshotPathTemplate: "{testDir}/capturas/{arg}{ext}",
  reporter: [["list"]],
  use: { baseURL: "http://127.0.0.1:4173", viewport: { width: 1280, height: 900 } },
  expect: { toHaveScreenshot: { maxDiffPixelRatio: 0.01, animations: "disabled" } },
  webServer: {
    command: "npm run build && npm run preview -- --strictPort --host 127.0.0.1",
    url: "http://127.0.0.1:4173",
    reuseExistingServer: !process.env.CI,
    timeout: 180_000,
  },
});
