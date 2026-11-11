import { describe, expect, it } from "vitest";
import type { OperacionCopiloto } from "./api";
import { colocarNuevos, describir, diferenciaCopiloto } from "./diferenciaCopiloto";
import type { Grafo } from "./modelo";

const base: Grafo = {
  schema_version: "1.1",
  id: "g",
  nombre: "g",
  timeframe: "H1",
  nodos: [
    { id: "rapida", tipo: "indicador.ema", entradas: { serie: "precio.close" },
      params: { periodo: { valor: 20 } }, posicion: [0, 0] },
    { id: "lenta", tipo: "indicador.ema", entradas: { serie: "precio.close" },
      params: { periodo: { valor: 50 } }, posicion: [0, 140] },
    { id: "viejo", tipo: "indicador.rsi", entradas: { serie: "precio.close" }, posicion: [0, 280] },
  ],
};

describe("el Copilot en el lienzo", () => {
  it("marca lo añadido y lo cambiado, y lista lo borrado", () => {
    const propuesto: Grafo = {
      ...base,
      nodos: [
        { ...base.nodos[0]!, params: { periodo: { valor: 10 } } },
        { ...base.nodos[1]!, posicion: [500, 500] }, // moverlo no es cambiarlo
        { id: "sube", tipo: "logica.cruza_arriba", entradas: { a: "rapida", b: "lenta" } },
      ],
    };
    const d = diferenciaCopiloto(base, propuesto);
    expect(d.marcas).toEqual({ rapida: "cambiado", sube: "anadido" });
    expect(d.borrados).toEqual(["viejo"]);
  });

  it("coloca los nodos nuevos por capas, a la derecha de los que había", () => {
    const g = colocarNuevos({
      ...base,
      nodos: [
        ...base.nodos,
        { id: "sube", tipo: "logica.cruza_arriba", entradas: { a: "rapida", b: "lenta" } },
        { id: "compra", tipo: "orden.mercado", entradas: { senal: "sube" } },
        { id: "riesgo", tipo: "riesgo.porcentaje", entradas: { orden: "compra" } },
      ],
    });
    const pos = Object.fromEntries(g.nodos.map((n) => [n.id, n.posicion]));
    expect(pos.rapida).toEqual([0, 0]); // los de antes no se mueven
    expect(pos.sube![0]).toBeGreaterThan(0);
    expect(pos.compra![0]).toBeGreaterThan(pos.sube![0]);
    expect(pos.riesgo![0]).toBeGreaterThan(pos.compra![0]);
  });

  it("describe cada operación en una línea", () => {
    const op: OperacionCopiloto = {
      op: "cambiar_parametro", nodo: "rapida", tipo: "", entrada: "", origen: "",
      param: "periodo", valor: "10", entradas: [], params: [], motivo: "más rápida",
    };
    expect(describir(op)).toBe("rapida: periodo = 10");
    expect(describir({ ...op, op: "eliminar" })).toBe("Borra rapida");
  });
});
