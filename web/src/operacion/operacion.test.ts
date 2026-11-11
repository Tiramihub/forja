import { describe, expect, it } from "vitest";
import { curvaAcumulada, esCripto, estadoSesion, seReanuda, type SesionPapel } from "./operacion";

describe("operación", () => {
  it("la curva del EA es el beneficio acumulado", () => {
    expect(curvaAcumulada([1, -0.5, 2.25])).toEqual([1, 0.5, 2.75]);
    expect(curvaAcumulada([])).toEqual([]);
  });

  it("el papel propio es para cripto", () => {
    expect(esCripto("btcusdt")).toBe(true);
    expect(esCripto("XAUUSD")).toBe(false);
  });

  it("el estado de una sesión", () => {
    const s = { parada: false, estado: null } as unknown as SesionPapel;
    expect(estadoSesion(s)).toMatch(/primera barra/);
    expect(estadoSesion({ ...s, parada: true })).toMatch(/interruptor/);
    expect(estadoSesion({ ...s, sin_actualizar: true })).toMatch(/no está corriendo/);
    expect(seReanuda({ ...s, sin_actualizar: true })).toBe(true);
    expect(seReanuda(s)).toBe(false);
    expect(estadoSesion({ ...s, estado: { hasta: "2026-11-11T17:15:00Z" } })).toBe(
      "Hasta 2026-11-11 17:15",
    );
  });
});
