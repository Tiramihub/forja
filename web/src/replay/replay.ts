/** El replay (plan de la fase 7, §4): lo que se pide a la API y la lógica de la pantalla.
 *
 * Las velas llegan hasta el corte del holdout y nunca más allá (ADR-0037). Las órdenes se deciden
 * al cierre de la vela visible y el motor las ejecuta en la apertura de la siguiente; las métricas
 * de la sesión salen del motor de Forja (`/api/replay/sesion`), no se calculan aquí. */
import { ErrorApi } from "../lienzo/api";
import type { Grafo } from "../lienzo/modelo";

export interface Linea {
  id: string;
  /** Sobre las velas (una media, una banda) o en el panel de abajo (un RSI, un ATR). */
  precio: boolean;
  valores: (number | null)[];
}

/** Lo que devuelve `POST /api/replay/velas`; `t` en segundos UTC. */
export interface VelasReplay {
  t: number[];
  o: number[];
  h: number[];
  l: number[];
  c: number[];
  lineas: Linea[];
  punto: number;
  corte_holdout: string;
  primera: string;
  fin_de_datos: boolean;
  /** Las «velas del futuro» de Pattern Scalp (fase 8): por barra, el camino medio de sus vecinos
   * en las H siguientes, en retorno log acumulado. Una proyección medida, no una predicción. */
  proyeccion?: { nodo: string; horizonte: number; camino: (number[] | null)[]; aviso: string } | null;
}

export type Accion = "compra" | "venta" | "cerrar";

export interface OrdenManual {
  /** La apertura de la vela en cuyo cierre se decide (ISO). */
  ts: string;
  accion: Accion;
  lotes: number;
  stop: number | null;
  objetivo: number | null;
}

export interface OperacionReplay {
  orden: string;
  direccion: number;
  lotes: number;
  entrada_t: number;
  salida_t: number;
  precio_entrada: number;
  precio_salida: number;
  motivo: string;
  neto: number;
  r: number | null;
}

export interface SesionReplay {
  operaciones: OperacionReplay[];
  equity: number[];
  equity_t: number[];
  metricas: {
    n: number;
    neto: number;
    pf: number | null;
    sharpe: number | null;
    sqn: number | null;
    max_dd_pct: number | null;
    t: number | null;
  };
  hasta: string;
  corte_holdout: string;
  aviso: string;
}

export interface SesionGuardada {
  id?: string;
  nombre: string;
  simbolo: string;
  tf: string;
  desde: string;
  hasta: string;
  posicion: string | null;
  ordenes: OrdenManual[];
  capital?: number;
  /** "id:versión" de la estrategia cuyas líneas se ven. */
  estrategia?: string | null;
}

export interface FilaSesion {
  id: string;
  nombre: string;
  simbolo: string;
  tf: string;
  desde: string;
  posicion: string | null;
  guardada: string;
  ordenes: number;
}

async function pedir<T>(
  ruta: string,
  metodo = "GET",
  cuerpo?: unknown,
): Promise<T> {
  const r = await fetch(ruta, {
    method: metodo,
    headers:
      cuerpo === undefined ? undefined : { "Content-Type": "application/json" },
    body: cuerpo === undefined ? undefined : JSON.stringify(cuerpo),
  });
  if (!r.ok) {
    let detalle: unknown = undefined;
    try {
      detalle = ((await r.json()) as { detail?: unknown }).detail;
    } catch {
      /* sin cuerpo JSON */
    }
    throw new ErrorApi(r.status, detalle);
  }
  return (await r.json()) as T;
}

export const apiReplay = {
  velas: (p: {
    simbolo: string;
    tf: string;
    desde: string;
    barras?: number;
    grafo?: Grafo | null;
  }) => pedir<VelasReplay>("/api/replay/velas", "POST", p),
  sesion: (p: {
    simbolo: string;
    tf: string;
    desde: string;
    hasta: string;
    ordenes: OrdenManual[];
    capital?: number;
  }) => pedir<SesionReplay>("/api/replay/sesion", "POST", p),
  sesiones: () => pedir<FilaSesion[]>("/api/replay/sesiones"),
  leer: (id: string) => pedir<SesionGuardada>(`/api/replay/sesiones/${id}`),
  guardar: (s: SesionGuardada, id: string | null) =>
    id === null
      ? pedir<{ id: string }>("/api/replay/sesiones", "POST", s)
      : pedir<{ id: string }>(`/api/replay/sesiones/${id}`, "PUT", s),
};

/** Segundos UTC a ISO, lo que entiende la API. */
export function isoDe(t: number): string {
  return new Date(t * 1000).toISOString();
}

/** El índice de la primera vela que abre en `iso` o después (para saltar a una fecha). */
export function indiceDe(t: number[], iso: string): number {
  const s = Date.parse(iso) / 1000;
  if (Number.isNaN(s)) return -1;
  let a = 0;
  let b = t.length;
  while (a < b) {
    const m = (a + b) >> 1;
    if ((t[m] as number) < s) a = m + 1;
    else b = m;
  }
  return a < t.length ? a : -1;
}

/** Una distancia escrita en puntos, en precio (lo que pide el motor). Vacía o no positiva: null. */
export function distancia(puntos: string, punto: number): number | null {
  const x = Number(puntos.replace(",", "."));
  if (!puntos.trim() || !Number.isFinite(x) || x <= 0) return null;
  return x * punto;
}

/** Lo que queda abierto en la posición actual: las operaciones que el motor cerró al final de los
 * datos (siguen vivas, el replay aún no ha llegado a su salida). */
export function abiertas(s: SesionReplay | undefined): OperacionReplay[] {
  return s ? s.operaciones.filter((o) => o.motivo === "fin_datos") : [];
}

export function cerradas(s: SesionReplay | undefined): OperacionReplay[] {
  return s ? s.operaciones.filter((o) => o.motivo !== "fin_datos") : [];
}

/** Las órdenes decididas hasta la vela `t` (segundos), incluida: al rebobinar, las de después
 * se borran. */
export function ordenesHasta(ordenes: OrdenManual[], t: number): OrdenManual[] {
  return ordenes.filter((o) => Date.parse(o.ts) / 1000 <= t);
}

/** Los puntos de la proyección desde la vela `pos`: la vela misma y las H siguientes, a la
 * distancia de una barra, con el precio del camino medio. Sin camino en esa vela, ninguno. */
export function puntosProyeccion(v: VelasReplay, pos: number): { time: number; value: number }[] {
  const camino = v.proyeccion?.camino[pos];
  const t = v.t[pos];
  const c = v.c[pos];
  if (!camino || t === undefined || c === undefined) return [];
  const paso = pos > 0 ? t - (v.t[pos - 1] as number) : (v.t[1] ?? t + 3600) - t;
  return [
    { time: t, value: c },
    ...camino.map((r, h) => ({ time: t + (h + 1) * paso, value: c * Math.exp(r) })),
  ];
}

/** Las velas por segundo de cada velocidad del play. */
export const VELOCIDADES = [1, 2, 5, 10, 25] as const;

/** La posición siguiente: avanza `n` velas sin pasar de la última que hay. */
export function avanzar(pos: number, n: number, total: number): number {
  return Math.max(0, Math.min(total - 1, pos + n));
}

/** Las órdenes que pueden ir en la vela `t`: cerrar solo si hay algo abierto o pendiente. */
export function puedeCerrar(
  ordenes: OrdenManual[],
  abiertasAhora: number,
  t: string,
): boolean {
  if (abiertasAhora > 0) return true;
  const ultimaCerrar = ordenes.map((o) => o.accion).lastIndexOf("cerrar");
  return ordenes
    .slice(ultimaCerrar + 1)
    .some((o) => o.accion !== "cerrar" && o.ts === t);
}
