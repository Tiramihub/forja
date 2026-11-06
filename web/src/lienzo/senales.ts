/** De lo que sirve la API (vista previa y flujo) a lo que dibujan las velas y los cables.
 *
 * Solo señales, nunca resultados (ADR-0036): aquí no hay operaciones, ni beneficio, ni métricas.
 */
import type { FlujoSenales, VistaPrevia } from "./api";
import type { Grafo } from "./modelo";

export interface Vela {
  time: number; // segundos UTC de la apertura
  open: number;
  high: number;
  low: number;
  close: number;
}

export interface Marca {
  time: number;
  position: "aboveBar" | "belowBar";
  shape: "circle" | "arrowUp" | "arrowDown";
  color: string;
  text?: string;
  size?: number;
}

export type Direccion = "largo" | "corto";

/** ns UTC a segundos. Los ns no caben exactos en un número de JS, pero los segundos sí. */
export function aSegundos(ns: number): number {
  return Math.floor(ns / 1e9);
}

export function velas(v: VistaPrevia): Vela[] {
  return v.ts.map((t, i) => ({
    time: aSegundos(t),
    open: v.o[i] ?? NaN,
    high: v.h[i] ?? NaN,
    low: v.l[i] ?? NaN,
    close: v.c[i] ?? NaN,
  }));
}

export function direcciones(grafo: Grafo): Record<string, Direccion> {
  const d: Record<string, Direccion> = {};
  for (const n of grafo.nodos) {
    if (!n.tipo.startsWith("orden.")) continue;
    d[n.id] = n.params?.direccion?.valor === "corto" ? "corto" : "largo";
  }
  return d;
}

/** La señal se marca en el cierre de su barra (un punto) y la entrada en la apertura de la
 * siguiente (una flecha), como la ejecuta el motor. La última señal aún no tiene entrada. */
export function marcas(
  v: VistaPrevia,
  dir: Record<string, Direccion>,
  colores: Record<string, string>,
): Marca[] {
  const lista: Marca[] = [];
  for (const [orden, barras] of Object.entries(v.senales)) {
    const color = colores[orden] ?? "#888";
    const corto = dir[orden] === "corto";
    for (const j of barras) {
      const t = v.ts[j];
      if (t !== undefined) {
        lista.push({
          time: aSegundos(t),
          position: corto ? "aboveBar" : "belowBar",
          shape: "circle",
          color,
          size: 0.5,
        });
      }
    }
    for (const j of v.entradas[orden] ?? []) {
      const t = j >= 0 ? v.ts[j] : undefined;
      if (t === undefined) continue;
      lista.push({
        time: aSegundos(t),
        position: corto ? "aboveBar" : "belowBar",
        shape: corto ? "arrowDown" : "arrowUp",
        color,
        text: orden,
      });
    }
  }
  return lista.sort((a, b) => a.time - b.time);
}

/** % de barras con la señal encendida, por entrada de destino (`nodo.entrada`). */
export function mapaCalor(f: FlujoSenales | undefined): Record<string, number> {
  const m: Record<string, number> = {};
  for (const c of f?.cables ?? []) m[c.destino] = c.pct;
  return m;
}

/** A partir de este % de barras encendidas, un cable «fluye» del todo. Un evento (un cruce) es
 * un pulso de una barra: con el 2 % ya salta a menudo. Una señal continua necesita más. */
export const UMBRAL_FLUYE: Record<"senal" | "evento", number> = { senal: 20, evento: 2 };

/** De 0 (bloqueado) a 1 (fluye), en escala logarítmica hasta el umbral de su tipo. */
export function nivelCalor(pct: number, tipo: "senal" | "evento" = "senal"): number {
  if (!(pct > 0)) return 0;
  return Math.min(1, Math.log10(1 + (20 * pct) / UMBRAL_FLUYE[tipo]) / Math.log10(21));
}

export function colorCalor(pct: number, tipo: "senal" | "evento" = "senal"): string {
  const t = Math.round(nivelCalor(pct, tipo) * 100);
  return `color-mix(in oklab, var(--ok) ${t}%, var(--error))`;
}

export function textoPct(pct: number): string {
  if (pct === 0) return "0 %";
  if (pct < 0.1) return "< 0,1 %";
  return `${pct.toFixed(pct < 10 ? 1 : 0).replace(".", ",")} %`;
}

export const ESTILOS: Record<string, string> = {
  scalping: "Scalping",
  intradia: "Intradía",
  swing: "Swing",
};
