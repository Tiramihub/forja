import { expect, test } from "@playwright/test";

test.beforeEach(async ({ page }) => {
  await page.goto("/diseno");
  await page.evaluate(() => document.fonts.ready);
});

test("la página /diseno carga en español con los dos temas", async ({ page }) => {
  await expect(page.getByRole("heading", { name: "Sistema de diseño" })).toBeVisible();
  await expect(page.locator("#tema-oscuro")).toBeVisible();
  await expect(page.locator("#tema-claro")).toBeVisible();
});

test("captura del tema oscuro", async ({ page }) => {
  await expect(page.locator("#tema-oscuro")).toHaveScreenshot("diseno-oscuro.png");
});

test("captura del tema claro", async ({ page }) => {
  await expect(page.locator("#tema-claro")).toHaveScreenshot("diseno-claro.png");
});

test("el botón alterna el tema de la aplicación", async ({ page }) => {
  await expect(page.locator("html")).toHaveAttribute("data-theme", "oscuro");
  await page.getByRole("button", { name: /Tema de la aplicación/ }).click();
  await expect(page.locator("html")).toHaveAttribute("data-theme", "claro");
});
