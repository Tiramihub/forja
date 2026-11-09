import { describe, expect, it } from "vitest";
import { pedido } from "../lienzo/Trabajos";
import { leerMarcas, pct, serieHoras, valorP } from "./quantlab";

describe("Quant Lab", () => {
  it("lee las marcas sin vacías ni repetidas", () => {
    expect(leerMarcas("2024-01-02T10:00:00Z\n\n2024-01-02T10:00:00Z, 2024-01-03T11:00:00Z")).toEqual([
      "2024-01-02T10:00:00Z",
      "2024-01-03T11:00:00Z",
    ]);
  });
  it("formatea retornos, valores p y horas", () => {
    expect(pct(0.00123, 3, true)).toBe("+0,123 %");
    expect(pct(null)).toBe("—");
    expect(valorP(0.0004)).toBe("< 0,001");
    expect(serieHoras({ "3": 2 })[3]).toBe(2);
  });
  it("pide los trabajos del Quant Lab con el puerto y las marcas", () => {
    const op = { simbolo: "XAUUSD", tf: "H1", rapida: true, lenguaje: "mql5" as const, compilar: false };
    expect(pedido("quantlab", 3, 2, { ...op, puerto: "x.evento", direccion: "corto" })).toEqual({
      tipo: "quantlab",
      version: { estrategia: 3, numero: 2 },
      opciones: { data: "XAUUSD", tf: "H1", puerto: ["x.evento"], direccion: "corto" },
    });
    expect(pedido("inversa", 3, 2, { ...op, puerto: "x.evento", marcas: ["a"] }).opciones).toEqual({
      data: "XAUUSD",
      tf: "H1",
      puerto: "x.evento",
      marca: ["a"],
    });
  });
});

import { porRegimen, type Operacion } from "./BacktestDatos";

describe("Runner: desglose por régimen", () => {
  it("agrupa por el régimen al entrar y deja fuera las que no lo tienen", () => {
    const op = (regimen: string | null, neto: number) => ({ regimen, neto }) as unknown as Operacion;
    const f = porRegimen([op("choque", -2), op("reversivo", 3), op("reversivo", -1), op(null, 5)]);
    expect(f.map((x) => [x.regimen, x.n, x.neto])).toEqual([
      ["reversivo", 2, 2],
      ["choque", 1, -2],
    ]);
    expect(f[0]?.ganadoras).toBe(50);
  });
});
