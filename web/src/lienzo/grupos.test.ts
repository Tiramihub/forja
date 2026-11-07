import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";
import { Catalogo } from "./catalogo";
import {
  agrupar,
  anadirNota,
  borrarNodos,
  borrarNota,
  cambiarNota,
  desagrupar,
  ErrorEdicion,
  grupos,
  plegar,
  renombrar,
} from "./edicion";
import { aVista, PREFIJO_GRUPO, PREFIJO_MACRO } from "./flujo";
import { canonico, canonicoLogica, type Compatibles, type Grafo, type TipoNodo } from "./modelo";
import copia from "./pruebas/catalogo.json";

const cat = new Catalogo(
  copia.catalogo as unknown as TipoNodo[],
  copia.puertos.compatibles as Compatibles,
);

function cruce(): Grafo {
  const ruta = resolve(__dirname, "../../../tests/paridad/estrategias/01_cruce_ema.json");
  return JSON.parse(readFileSync(ruta, "utf-8")) as Grafo;
}

describe("grupos y notas del lienzo (ADR-0039)", () => {
  it("agrupar no toca la lógica y deshacer el grupo deja el grafo como estaba", () => {
    const g = cruce();
    const r = agrupar(g, ["rapida", "lenta"], "Medias");
    expect(grupos(r.grafo)).toEqual([
      { id: "grupo", nombre: "Medias", nodos: ["rapida", "lenta"] },
    ]);
    expect(canonicoLogica(r.grafo)).toBe(canonicoLogica(g));
    expect(canonico(desagrupar(r.grafo, r.id))).toBe(canonico(g)); // sin `lienzo` vacío
    expect(() => agrupar(g, ["rapida"])).toThrow(ErrorEdicion);
  });

  it("borrar o renombrar un nodo mantiene los grupos coherentes", () => {
    const g = agrupar(cruce(), ["rapida", "lenta"]).grafo;
    expect(grupos(borrarNodos(g, ["rapida"]))[0]?.nodos).toEqual(["lenta"]);
    expect(grupos(borrarNodos(g, ["rapida", "lenta"]))).toEqual([]);
    expect(grupos(renombrar(g, "rapida", "ema_rapida", cat))[0]?.nodos).toEqual([
      "ema_rapida",
      "lenta",
    ]);
  });

  it("un grupo plegado es un macro-nodo con los cables que cruzan su borde", () => {
    const g = cruce();
    const plegado = plegar(agrupar(g, ["rapida", "lenta"]).grafo, "grupo", true);
    const abierto = aVista(g, cat);
    const v = aVista(plegado, cat);
    const ids = v.nodos.map((n) => n.id);
    expect(ids).toContain(`${PREFIJO_MACRO}grupo`);
    expect(ids).not.toContain("rapida");
    expect(ids).not.toContain("lenta");
    const macro = v.nodos.find((n) => n.id === `${PREFIJO_MACRO}grupo`);
    expect(macro?.type).toBe("macro");
    // Las salidas de las medias van ahora desde el macro-nodo, con su nombre de dentro.
    const desdeMacro = v.cables.filter((c) => c.source === `${PREFIJO_MACRO}grupo`);
    expect(desdeMacro.length).toBeGreaterThan(0);
    expect(desdeMacro.every((c) => /^(rapida|lenta)\./.test(c.sourceHandle ?? ""))).toBe(true);
    // Ningún cable se pierde salvo los de dentro del grupo; los destinos siguen en `data`.
    expect(v.cables.length).toBeLessThanOrEqual(abierto.cables.length);
    for (const c of v.cables) expect(c.data?.destino).toBeTruthy();
    // Desplegado: un marco detrás y los nodos de nuevo.
    const otra = aVista(plegar(plegado, "grupo", false), cat);
    expect(otra.nodos.find((n) => n.id === `${PREFIJO_GRUPO}grupo`)?.type).toBe("grupo");
    expect(otra.nodos.map((n) => n.id)).toContain("rapida");
  });

  it("notas: añadir, escribir, mover y quitar", () => {
    const g = cruce();
    const r = anadirNota(g, [10.4, 20.6], "Probar 30");
    expect(r.grafo.lienzo?.notas).toEqual([{ id: "nota", texto: "Probar 30", posicion: [10, 21] }]);
    const otra = cambiarNota(r.grafo, r.id, { texto: "Mejor 40", posicion: [5, 5] });
    expect(otra.lienzo?.notas?.[0]).toMatchObject({ texto: "Mejor 40", posicion: [5, 5] });
    expect(aVista(otra, cat).nodos.some((n) => n.type === "nota")).toBe(true);
    expect(canonico(borrarNota(otra, r.id))).toBe(canonico(g));
  });
});
