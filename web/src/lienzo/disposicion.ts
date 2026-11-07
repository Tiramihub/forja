/** Autodisposición con elkjs (capas de izquierda a derecha, como corre la señal). */
import type { ELK as Motor, ElkExtendedEdge, ElkNode } from "elkjs/lib/elk-api";
import type { Catalogo } from "./catalogo";
import { fuentesUsadas, resolver } from "./edicion";
import { ALTO_NODO, ANCHO_NODO, esFuente, idVista, nodoDeVista } from "./flujo";
import type { Grafo } from "./modelo";

export interface Disposicion {
  nodos: Map<string, [number, number]>;
  fuentes: Record<string, [number, number]>;
}

let elk: Promise<Motor> | null = null;

/** elkjs pesa más de 1 MB: se carga la primera vez que hace falta, no al abrir la página. */
function motor(): Promise<Motor> {
  elk ??= import("elkjs/lib/elk.bundled.js").then(({ default: ELK }) => new ELK());
  return elk;
}

const OPCIONES = {
  "elk.algorithm": "layered",
  "elk.direction": "RIGHT",
  "elk.spacing.nodeNode": "40",
  "elk.layered.spacing.nodeNodeBetweenLayers": "90",
  "elk.layered.nodePlacement.strategy": "BRANDES_KOEPF",
  "elk.layered.crossingMinimization.semiInteractive": "false",
  "elk.randomSeed": "1",
};

/** Posiciones para todos los nodos y fuentes. Determinista: el mismo grafo da lo mismo. */
export async function disponer(
  grafo: Grafo,
  cat: Catalogo,
  fuentesSueltas: string[] = [],
): Promise<Disposicion> {
  const fuentes = [...new Set([...fuentesUsadas(grafo, cat), ...fuentesSueltas])].sort();
  const hijos: ElkNode[] = [
    ...fuentes.map((f) => ({ id: idVista(f, true), width: ANCHO_NODO, height: ALTO_NODO })),
    ...grafo.nodos.map((n) => ({ id: n.id, width: ANCHO_NODO, height: ALTO_NODO })),
  ];
  const ids = new Set(hijos.map((h) => h.id));
  const cables: ElkExtendedEdge[] = [];
  for (const n of grafo.nodos) {
    for (const [entrada, ref] of Object.entries(n.entradas ?? {})) {
      const o = resolver(ref, grafo, cat);
      const origen = o && idVista(o.nodo, o.fuente);
      if (!origen || !ids.has(origen)) continue;
      cables.push({ id: `${origen}>${n.id}.${entrada}`, sources: [origen], targets: [n.id] });
    }
  }
  const r = await (
    await motor()
  ).layout({ id: "raiz", layoutOptions: OPCIONES, children: hijos, edges: cables });
  const nodos = new Map<string, [number, number]>();
  const posFuentes: Record<string, [number, number]> = {};
  for (const h of r.children ?? []) {
    const p: [number, number] = [Math.round(h.x ?? 0), Math.round(h.y ?? 0)];
    if (esFuente(h.id)) posFuentes[nodoDeVista(h.id)] = p;
    else nodos.set(h.id, p);
  }
  return { nodos, fuentes: posFuentes };
}
