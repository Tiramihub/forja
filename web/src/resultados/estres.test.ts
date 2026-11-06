import { describe, expect, it } from "vitest";
import {
  AVISO_ESTRES,
  bandasEnFechas,
  histograma,
  type DatosEstres,
} from "./estres";
import { ficherosEa, lenguajeDe } from "./exportacion";
import { criteriosParidad, fechaNs, UMBRALES, type ResultadoParidad } from "./paridad";

const DIA_MS = 86_400_000;

describe("estrés (Vision Lab)", () => {
  it("el aviso es el del ADR-0016 y no habla de precisión", () => {
    expect(AVISO_ESTRES).toBe("Escenarios simulados a partir del pasado. No es una predicción.");
    expect(AVISO_ESTRES.toLowerCase()).not.toContain("fiabilidad");
  });

  it("las bandas se ponen en fechas a partir del inicio, un día por punto", () => {
    const inicio = "2024-01-01T00:00:00Z";
    const b = bandasEnFechas(inicio, {
      dia: [1, 2, 3],
      p5: [1, 2, 3],
      p25: [2, 3, 4],
      p50: [3, 4, 5],
      p75: [4, 5, 6],
      p95: [5, 6, 7],
    });
    const t0 = Date.parse(inicio);
    expect(b.p50).toEqual([
      [t0 + DIA_MS, 3],
      [t0 + 2 * DIA_MS, 4],
      [t0 + 3 * DIA_MS, 5],
    ]);
    expect(b.p5).toHaveLength(3);
  });

  it("sin bandas no hay nada que dibujar", () => {
    const b = bandasEnFechas("2024-01-01T00:00:00Z", {});
    expect(b.p50).toEqual([]);
  });

  it("el histograma reparte todos los valores y cuadra con el total", () => {
    const valores = [-10, -5, 0, 1, 2, 3, 4, 5, 6, 10];
    const h = histograma(valores, 4);
    expect(h.cajas).toHaveLength(4);
    expect(h.cajas.reduce((a, c) => a + c.n, 0)).toBe(valores.length);
    expect(h.cajas[0]?.desde).toBe(-10);
    expect(h.cajas.at(-1)?.hasta).toBe(10);
  });

  it("el histograma ignora lo no finito y aguanta valores iguales", () => {
    expect(histograma([Number.NaN, Number.POSITIVE_INFINITY], 5).cajas).toEqual([]);
    const h = histograma([3, 3, 3], 5);
    expect(h.cajas.reduce((a, c) => a + c.n, 0)).toBe(3);
  });

  it("DatosEstres admite un resultado sin diseño", () => {
    const d = { disenada: false } as Pick<DatosEstres, "disenada">;
    expect(d.disenada).toBe(false);
  });
});

describe("exportación", () => {
  it("separa el código, el compilado y el registro", () => {
    const f = ficherosEa([
      { nombre: "e1.mq5", bytes: 10 },
      { nombre: "e1.ex5", bytes: 20 },
      { nombre: "e1.log", bytes: 5 },
      { nombre: "otro.txt", bytes: 1 },
    ]);
    expect(f.codigo?.nombre).toBe("e1.mq5");
    expect(f.compilado?.nombre).toBe("e1.ex5");
    expect(f.registro?.nombre).toBe("e1.log");
  });

  it("un EA sin compilar se reconoce", () => {
    const f = ficherosEa([{ nombre: "e1.mq4", bytes: 10 }]);
    expect(f.codigo?.nombre).toBe("e1.mq4");
    expect(f.compilado).toBeNull();
    expect(lenguajeDe("e1.mq4")).toBe("MQL4");
    expect(lenguajeDe("e1.mq5")).toBe("MQL5");
  });
});

describe("paridad", () => {
  const base: ResultadoParidad = {
    n_motor: 100,
    n_mt5: 100,
    coincidentes: 98,
    pct_coincidencia: 98,
    neto_motor: 1000,
    neto_mt5: 990,
    dif_neto_pct: 1,
    pasa: true,
    dinero_movido: 5000,
    dif_movido_pct: 0.2,
    primera_divergencia: null,
    solo_motor: [],
    solo_mt5: [],
  };

  it("los umbrales son los de la spec (§11 y ADR-0031)", () => {
    expect(UMBRALES).toEqual({ coincidencia: 95, neto: 5, movido: 1 });
  });

  it("cada criterio dice si pasa", () => {
    const c = criteriosParidad(base);
    expect(c.map((x) => x.pasa)).toEqual([true, true]);
  });

  it("el beneficio puede pasar por el dinero movido aunque el % del neto se dispare", () => {
    const c = criteriosParidad({ ...base, dif_neto_pct: 40, dif_movido_pct: 0.5 });
    expect(c[1]?.pasa).toBe(true);
  });

  it("falla con poca coincidencia", () => {
    const c = criteriosParidad({ ...base, pct_coincidencia: 90 });
    expect(c[0]?.pasa).toBe(false);
  });

  it("falla si el neto no cuadra ni por % ni por dinero movido", () => {
    const c = criteriosParidad({ ...base, dif_neto_pct: 12, dif_movido_pct: 3 });
    expect(c[1]?.pasa).toBe(false);
  });

  it("sin neto de referencia en MT5 se mira solo el dinero movido", () => {
    const c = criteriosParidad({ ...base, dif_neto_pct: null, dif_movido_pct: 0.4 });
    expect(c[1]?.pasa).toBe(true);
    const sin = criteriosParidad({ ...base, dif_neto_pct: null, dif_movido_pct: null });
    expect(sin[1]?.pasa).toBe(false);
  });

  it("las fechas de las divergencias salen de ns UTC", () => {
    expect(fechaNs(1_704_067_200_000_000_000)).toBe("2024-01-01 00:00");
  });
});
