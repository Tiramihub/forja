import { describe, expect, it } from "vitest";
import {
  celdasDelMapa,
  cifra,
  cortesDeSuperficie,
  esAutoPro,
  esExclusion,
  exclusionesOptimizadas,
  ordenarMapas,
  porcentaje,
  valoresDeParametros,
  type Candidato,
  type Mapa,
  type ResultadosOptimizacion,
} from "./OptimizacionDatos";

const cand = (valores: Candidato["valores"]): Candidato => ({
  valores,
  prueba_id: 1,
  puntuacion: 1.2,
  meseta: { clase: "meseta", mediana: 1, p10: 0.5, pct_rentables: 80, vecinos: 54 },
});

const r = (metodo: string, top: Candidato[]): ResultadosOptimizacion => ({
  tramo: { desde: "a", hasta: "b", corte_holdout: "c" },
  config: { metodo, presupuesto: 9000, finalistas: 20, top: 5 },
  objetivo: {},
  espacio: [
    { clave: "ema.periodo", valores: [5, 10] },
    { clave: "excl_dias.lunes", valores: ["operar", "excluir"] },
    { clave: "ord.direccion", valores: ["largo", "corto"] },
  ],
  evaluadas_busqueda: 10,
  evaluadas: 20,
  top,
  candidatos: top,
  mapas: [],
});

const mapa: Mapa = {
  x: "a.p",
  y: "b.q",
  valores_x: [1, 2],
  valores_y: ["u", "v", "w"],
  z: [
    [0.5, null, 2],
    [-1, 0, null],
  ],
};

describe("optimización", () => {
  it("el Auto-Pro se reconoce por el método", () => {
    expect(esAutoPro(r("autopro", []))).toBe(true);
    expect(esAutoPro(r("rejilla", []))).toBe(false);
  });

  it("separa las exclusiones de los parámetros", () => {
    expect(esExclusion("excl_dias.lunes")).toBe(true);
    expect(esExclusion("excl_horas.desde_hora")).toBe(true);
    expect(esExclusion("ord.direccion")).toBe(true);
    expect(esExclusion("ema.periodo")).toBe(false);
    const c = cand({ "ema.periodo": 10, "excl_dias.lunes": "excluir", "ord.direccion": "largo" });
    expect(valoresDeParametros(c)).toEqual([{ clave: "ema.periodo", texto: "10" }]);
    expect(exclusionesOptimizadas(r("autopro", [c])).map((e) => e.texto)).toEqual([
      "excluir",
      "largo",
    ]);
    expect(exclusionesOptimizadas(r("autopro", []))).toEqual([]);
  });

  it("las celdas del mapa omiten las no evaluadas y dan el rango", () => {
    const { datos, min, max } = celdasDelMapa(mapa);
    expect(datos).toEqual([
      [0, 0, 0.5],
      [0, 2, 2],
      [1, 0, -1],
      [1, 1, 0],
    ]);
    expect([min, max]).toEqual([-1, 2]);
    expect(celdasDelMapa({ ...mapa, z: [[null]] }).datos).toEqual([]);
  });

  it("los cortes de la superficie van por valor del eje y", () => {
    const c = cortesDeSuperficie(mapa);
    expect(c.map((x) => x.nombre)).toEqual(["u", "v", "w"]);
    expect(c[0]?.puntos).toEqual([0.5, -1]);
    expect(c[2]?.puntos).toEqual([2, null]);
  });

  it("los mapas de la estrategia van antes que los de las exclusiones", () => {
    const m = (x: string, y: string): Mapa => ({ ...mapa, x, y });
    const orden = ordenarMapas([
      m("excl_horas.desde_hora", "excl_horas.hasta_hora"),
      m("a.p", "b.q"),
    ]);
    expect(orden.map((o) => o.x)).toEqual(["a.p", "excl_horas.desde_hora"]);
  });

  it("formatea sin inventar lo que falta", () => {
    expect(cifra(null)).toBe("—");
    expect(cifra(Number.NaN)).toBe("—");
    expect(cifra(1.23456, 2)).toBe("1,23");
    expect(porcentaje(80)).toBe("80 %");
    expect(porcentaje(null)).toBe("—");
  });
});
