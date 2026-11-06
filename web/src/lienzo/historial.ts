/** Deshacer y rehacer sin límite: una pila de grafos (son inmutables, así que no se copian). */
import type { Grafo } from "./modelo";

export interface Historial {
  pasado: Grafo[];
  presente: Grafo;
  futuro: Grafo[];
}

export function iniciar(grafo: Grafo): Historial {
  return { pasado: [], presente: grafo, futuro: [] };
}

/** Un cambio nuevo borra lo que se podía rehacer. Si el grafo es el mismo, no hay paso. */
export function aplicar(h: Historial, grafo: Grafo): Historial {
  if (grafo === h.presente || JSON.stringify(grafo) === JSON.stringify(h.presente)) return h;
  return { pasado: [...h.pasado, h.presente], presente: grafo, futuro: [] };
}

/** Cambia el presente sin dejar paso (la disposición inicial de un grafo sin posiciones). */
export function sustituir(h: Historial, grafo: Grafo): Historial {
  return { ...h, presente: grafo };
}

export function deshacer(h: Historial): Historial {
  const anterior = h.pasado.at(-1);
  if (!anterior) return h;
  return { pasado: h.pasado.slice(0, -1), presente: anterior, futuro: [h.presente, ...h.futuro] };
}

export function rehacer(h: Historial): Historial {
  const siguiente = h.futuro[0];
  if (!siguiente) return h;
  return { pasado: [...h.pasado, h.presente], presente: siguiente, futuro: h.futuro.slice(1) };
}
