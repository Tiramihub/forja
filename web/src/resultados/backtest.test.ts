import { describe, expect, it } from "vitest";
import {
  aMs,
  aSegundos,
  celdasMapa,
  curvaDrawdown,
  curvaEquity,
  escalares,
  histograma,
  marcasOperaciones,
  muestrear,
  numero,
  pagina,
  porPeriodo,
  puntosMaeMfe,
  totalPaginas,
  type Operacion,
} from "./BacktestDatos";

const op = (p: Partial<Operacion>): Operacion => ({
  orden: "o1",
  direccion: 1,
  lotes: 0.1,
  entrada_ts: 1_704_067_200 * 1e9,
  salida_ts: 1_704_070_800 * 1e9,
  precio_entrada: 1,
  precio_salida: 2,
  motivo: "objetivo",
  bruto: 1,
  comision: 0,
  swap: 0,
  neto: 1,
  mae: 0.1,
  mfe: 0.5,
  noches: 0,
  r: 1,
  regimen: null,
  ...p,
});

describe("formato", () => {
  it("números a la española, con raya para null y NaN e infinito según el signo", () => {
    expect(numero(1234.5)).toBe("1 234,50");
    expect(numero(-1234567.891, 1)).toBe("-1 234 567,9");
    expect(numero(null)).toBe("—");
    expect(numero(NaN)).toBe("—");
    expect(numero(Infinity)).toBe("∞");
    expect(numero(-Infinity)).toBe("—");
    expect(numero(0.123456, 4)).toBe("0,1235");
  });
  it("solo los campos escalares de un grupo", () => {
    expect(escalares({ a: 1, b: null, c: { x: 1 }, d: "t" })).toEqual([
      ["a", 1],
      ["b", null],
      ["d", "t"],
    ]);
  });
  it("ns a ms y segundos", () => {
    expect(aMs(1_704_067_200_000_000_000)).toBe(1_704_067_200_000);
    expect(aSegundos(1_704_067_200_000_000_000)).toBe(1_704_067_200);
  });
});

describe("series", () => {
  it("muestrear conserva el primero y el último", () => {
    const v = Array.from({ length: 10_001 }, (_, i) => i);
    const m = muestrear(v, 1000);
    expect(m.length).toBeLessThanOrEqual(1002);
    expect(m[0]).toBe(0);
    expect(m.at(-1)).toBe(10_000);
    expect(muestrear([1, 2, 3], 10)).toEqual([1, 2, 3]);
  });
  it("la curva y el drawdown salen de la misma serie", () => {
    const p = [100, 110, 99, 120].map((equity, i) => ({
      ts: i * 1e9 * 60,
      equity,
    }));
    expect(curvaEquity(p).map((x) => x[1])).toEqual([100, 110, 99, 120]);
    const dd = curvaDrawdown(p).map((x) => x[1]);
    expect(dd[0]).toBe(0);
    expect(dd[1]).toBe(0);
    expect(dd[2]).toBeCloseTo(-10, 9);
    expect(dd[3]).toBe(0);
  });
  it("por año ordenado y celdas [hora, día, valor] del mapa", () => {
    expect(porPeriodo({ "2025": 1, "2024": 2 })).toEqual([
      ["2024", 2],
      ["2025", 1],
    ]);
    expect(porPeriodo(undefined)).toEqual([]);
    expect(
      celdasMapa([
        [1, 2],
        [3, 4],
      ]),
    ).toEqual([
      [0, 0, 1],
      [1, 0, 2],
      [0, 1, 3],
      [1, 1, 4],
    ]);
  });
  it("el histograma reparte todas las operaciones en columnas", () => {
    const h = histograma([-10, -5, 0, 5, 10], 4);
    expect(h).toHaveLength(4);
    expect(h.reduce((a, c) => a + c.n, 0)).toBe(5);
    expect(h[0]?.desde).toBe(-10);
    expect(h.at(-1)?.hasta).toBe(10);
    expect(histograma([])).toEqual([]);
    expect(histograma([3, 3])).toEqual([{ desde: 3, hasta: 3, n: 2 }]);
  });
  it("puntos MAE/MFE sin nulos y con el color por resultado", () => {
    const p = puntosMaeMfe([
      op({}),
      op({ mae: null }),
      op({ neto: -2, mae: 1, mfe: 0 }),
    ]);
    expect(p).toEqual([
      { mae: 0.1, mfe: 0.5, gana: true },
      { mae: 1, mfe: 0, gana: false },
    ]);
  });
});

describe("marcas de operaciones", () => {
  const colores = {
    largo: "azul",
    corto: "acento",
    gana: "ok",
    pierde: "error",
  };
  it("entrada con flecha según la dirección y salida con círculo según el neto", () => {
    const m = marcasOperaciones(
      [op({}), op({ direccion: -1, neto: -1 })],
      colores,
    );
    expect(m).toHaveLength(4);
    const largo = m.filter((x) => x.color === "azul");
    expect(largo[0]).toMatchObject({ shape: "arrowUp", position: "belowBar" });
    const corto = m.find((x) => x.color === "acento");
    expect(corto).toMatchObject({ shape: "arrowDown", position: "aboveBar" });
    expect(m.find((x) => x.color === "ok")?.shape).toBe("circle");
    expect(m.find((x) => x.color === "error")?.shape).toBe("circle");
    expect(m.map((x) => x.time)).toEqual(
      [...m.map((x) => x.time)].sort((a, b) => a - b),
    );
  });
  it("solo las que caen en la ventana", () => {
    const o = op({});
    expect(
      marcasOperaciones([o], colores, aSegundos(o.entrada_ts) + 1, Infinity),
    ).toHaveLength(1);
    expect(marcasOperaciones([o], colores, 0, 10)).toHaveLength(0);
  });
});

describe("paginación", () => {
  it("corta por páginas y cuenta al menos una", () => {
    const f = Array.from({ length: 250 }, (_, i) => i);
    expect(pagina(f, 2)).toHaveLength(50);
    expect(totalPaginas(250)).toBe(3);
    expect(totalPaginas(0)).toBe(1);
  });
});
