import { expect, test, type Page } from "@playwright/test";

/** El flujo completo de §14 contra la API de verdad, sobre un almacén sintético
 * (`scripts/e2e_api.py`): crear una estrategia, probarla, validarla, exportarla y su paridad
 * (simulada: la copia de una medida real en MT5), sin errores en la consola. */

const ESPERA_TRABAJO = 240_000;

function vigilarConsola(page: Page): string[] {
  const errores: string[] = [];
  page.on("console", (m) => {
    // Chrome avisa si un `beforeunload` llega sin gesto del usuario: no es un fallo de Forja.
    if (m.type() === "error" && !m.text().includes("beforeunload")) errores.push(m.text());
  });
  page.on("pageerror", (e) => errores.push(e.message));
  return errores;
}

async function esperarHecho(page: Page, tipo: string, n = 1): Promise<void> {
  const filas = page.locator(".trabajo").filter({ hasText: tipo }).filter({ hasText: "Hecho" });
  await expect(filas).toHaveCount(n, { timeout: ESPERA_TRABAJO });
}

test.describe.configure({ mode: "serial" });

test("crear, probar, validar, exportar y la paridad, sin errores", async ({ page }) => {
  test.setTimeout(15 * 60_000);
  const errores = vigilarConsola(page);

  // 1. Un proyecto nuevo.
  await page.goto("/proyectos");
  await page.getByLabel("Nombre del proyecto nuevo").fill("E2E");
  await page.getByRole("button", { name: "Crear", exact: true }).click();
  await expect(page.getByRole("region", { name: "Proyecto E2E" })).toBeVisible();

  // 2. Una estrategia desde la biblioteca, que abre el lienzo con la v1 guardada.
  await page.goto("/biblioteca");
  const tarjeta = page.locator(".biblioteca-tarjeta").filter({
    has: page.getByRole("heading", { name: "Cruce de medias", exact: true }),
  });
  await tarjeta.getByRole("button", { name: "Ver el reporte y usarla" }).click();
  await expect(tarjeta.getByText("Validación sintética")).toBeVisible();
  await tarjeta.getByRole("button", { name: "Crear y abrir en el lienzo" }).click();
  await expect(page).toHaveURL(/\/lienzo\/\d+/);
  await expect(page.getByText("Válido (G01-G12)")).toBeVisible({ timeout: 30_000 });
  await expect(page.locator(".barra-dato", { hasText: "HUELLA" })).toBeVisible();

  // 3. Los trabajos de un clic sobre la versión guardada.
  await page
    .getByRole("button", { name: "Trabajos: backtest, optimizar, validar, exportar" })
    .click();
  const panel = page.getByRole("region", { name: "Trabajos" });
  await expect(panel.getByLabel("Símbolo de los trabajos")).toHaveValue("XAUUSD");
  await panel.getByRole("button", { name: "Backtest", exact: true }).click();
  await esperarHecho(page, "Backtest");
  await panel.getByRole("button", { name: "Validar", exact: true }).click();
  await esperarHecho(page, "Validar");
  await panel.getByRole("button", { name: "Exportar", exact: true }).click();
  await esperarHecho(page, "Exportar");
  // El periodo por defecto termina antes del holdout (ADR-0037).
  await expect(panel.getByText(/termina antes del holdout/)).toBeVisible();
  await panel.getByRole("button", { name: "Paridad", exact: true }).click();
  await esperarHecho(page, "Paridad");

  // 4. Cada resultado abre su pantalla.
  const enlaces = await panel
    .getByRole("link", { name: "Ver resultado" })
    .evaluateAll((as) => as.map((a) => (a as HTMLAnchorElement).getAttribute("href") ?? ""));
  const codigo = await panel.getByRole("link", { name: "Código" }).first().getAttribute("href");
  expect(enlaces).toHaveLength(3); // backtest, validación y paridad (la exportación da su código)
  expect(codigo).toContain(".mq5");
  const titulos: string[] = [];
  for (const href of enlaces) {
    await page.goto(href);
    const h1 = page.locator(".resultado-cabecera h1");
    await expect(h1).toBeVisible({ timeout: 30_000 });
    titulos.push((await h1.textContent()) ?? "");
    await expect(page.getByText("Resultados sobre datos pasados").first()).toBeVisible();
  }
  expect(titulos.sort()).toEqual(["Backtest", "Paridad", "Validación"]);

  // 5. El resto de pantallas carga.
  await page.goto("/proyectos");
  await expect(page.getByRole("link", { name: "Cruce de medias" })).toBeVisible();
  await page.goto("/datos");
  await expect(page.getByRole("button", { name: /XAUUSD/ })).toBeVisible();
  await page.goto("/ajustes");
  await expect(page.getByRole("heading", { name: "MetaTrader 5" })).toBeVisible();
  await page.goto("/blueprint");
  await expect(page.getByRole("button", { name: /Test final/ })).toBeVisible();

  expect(errores, errores.join("\n")).toEqual([]);
});
