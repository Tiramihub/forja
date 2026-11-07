import { describe, expect, it } from "vitest";
import type { PlantillaResumen } from "./api";
import { BLUEPRINT_INICIAL, cambiarModo, filtrarPlantillas, PASOS, resumenReporte } from "./logica";

const P = (x: Partial<PlantillaResumen>): PlantillaResumen => ({
  id: "base-x",
  nombre: "X",
  descripcion: "",
  origen: "base",
  perfil: "tendencia",
  timeframe: "H1",
  simbolo: "XAUUSD",
  estilo: "intradia",
  nodos: 10,
  reporte: null,
  ...x,
});

describe("biblioteca", () => {
  it("filtra por origen, perfil y compatibilidad", () => {
    const ps = [
      P({ id: "a" }),
      P({ id: "b", origen: "referencia", perfil: "reversion", compatibilidad: "en_contra" }),
      P({ id: "c", compatibilidad: "neutra" }),
    ];
    const ids = (f: Parameters<typeof filtrarPlantillas>[1]) =>
      filtrarPlantillas(ps, f).map((p) => p.id);
    expect(ids({ origen: "", perfil: "", compatibles: false })).toEqual(["a", "b", "c"]);
    expect(ids({ origen: "referencia", perfil: "", compatibles: false })).toEqual(["b"]);
    expect(ids({ origen: "", perfil: "tendencia", compatibles: false })).toEqual(["a", "c"]);
    expect(ids({ origen: "", perfil: "", compatibles: true })).toEqual(["c"]);
  });

  it("resume el reporte sintético", () => {
    expect(resumenReporte(null)).toBeNull();
    expect(resumenReporte({ paseo: "rechazado", deriva: "rechazado" })).toBe("rechazado");
    expect(resumenReporte({ paseo: "rechazado", deriva: "fragil" })).toBe("rechazado / fragil");
    expect(resumenReporte({ paseo: null })).toBeNull();
  });
});

describe("blueprint", () => {
  it("tiene 6 pasos guiado y 9 avanzado, los dos acaban en el test", () => {
    expect(PASOS.guiado).toHaveLength(6);
    expect(PASOS.avanzado).toHaveLength(9);
    expect(PASOS.guiado.at(-1)?.[0]).toBe("test");
    expect(PASOS.avanzado.at(-1)?.[0]).toBe("test");
  });

  it("al volver a guiado quita la entrada corta y las exclusiones", () => {
    const av = cambiarModo(BLUEPRINT_INICIAL, "avanzado");
    const tocado = {
      ...av,
      corto: { ...av.entrada, familia: "supertrend" as const },
      exclusiones: { ...av.exclusiones, dias: ["lunes" as const], adx_minimo: 20 },
    };
    const g = cambiarModo(tocado, "guiado");
    expect(g.corto).toBeNull();
    expect(g.exclusiones).toEqual(BLUEPRINT_INICIAL.exclusiones);
    expect(cambiarModo(g, "guiado")).toBe(g);
  });
});
