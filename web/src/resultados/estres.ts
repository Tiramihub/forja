/** Lógica de la pantalla de estrés (Vision Lab, ADR-0016): lo que lee de `estres.json` y cómo se
 * pone en fechas y en cajas. Nada de esto se calcula aquí: el núcleo ya dio los percentiles. */

/** El aviso del ADR-0016, igual que el del núcleo (`core/validate/vision.py`). */
export const AVISO_ESTRES = "Escenarios simulados a partir del pasado. No es una predicción.";

export type Percentiles = Record<"p5" | "p25" | "p50" | "p75" | "p95", number | null>;

export interface BandasCrudas {
  dia?: number[];
  p5?: number[];
  p25?: number[];
  p50?: number[];
  p75?: number[];
  p95?: number[];
}

export interface DatosEstres {
  aviso: string;
  simbolo: string;
  tf: string;
  modelo: string;
  caminos: number;
  horizonte_dias: number;
  semilla: number;
  inicio: string;
  netos: number[];
  dd_pct: number[];
  neto: Percentiles;
  dd: Percentiles;
  sharpe: Percentiles;
  prob_perdida_pct: number;
  operaciones_mediana: number;
  bandas_equity: BandasCrudas;
  bandas_precio: BandasCrudas;
  historico: [number, number][];
  disenada: boolean;
}

export interface DatosDiseno {
  aviso: string;
  evaluadas: number;
  top: { valores: Record<string, number>; puntuacion: number; meseta: string }[];
}

export type Punto = [number, number];
export type BandasEnFechas = Record<"p5" | "p25" | "p50" | "p75" | "p95", Punto[]>;

const DIA_MS = 86_400_000;
const NIVELES = ["p5", "p25", "p50", "p75", "p95"] as const;

/** Las bandas de `estres.json` (un punto por día simulado, desde el día 1) en [ms, valor]. El día 1
 * es el siguiente al inicio de la simulación, que es el final del tramo anterior al corte. */
export function bandasEnFechas(inicioIso: string, b: BandasCrudas): BandasEnFechas {
  const t0 = Date.parse(inicioIso);
  const dias = b.dia ?? [];
  const salida = { p5: [], p25: [], p50: [], p75: [], p95: [] } as BandasEnFechas;
  for (const n of NIVELES) {
    const serie = b[n] ?? [];
    salida[n] = serie.flatMap((v, i): Punto[] => {
      const d = dias[i];
      return d === undefined || !Number.isFinite(v) ? [] : [[t0 + d * DIA_MS, v]];
    });
  }
  return salida;
}

export interface Caja {
  desde: number;
  hasta: number;
  n: number;
}

/** `n` cajas iguales entre el mínimo y el máximo de los valores finitos. */
export function histograma(valores: number[], n: number): { cajas: Caja[]; total: number } {
  const v = valores.filter((x) => Number.isFinite(x));
  if (!v.length || n < 1) return { cajas: [], total: 0 };
  const min = Math.min(...v);
  const max = Math.max(...v);
  const ancho = (max - min) / n || 1;
  const cajas: Caja[] = Array.from({ length: n }, (_, i) => ({
    desde: min + i * ancho,
    hasta: i === n - 1 ? Math.max(max, min + (i + 1) * ancho) : min + (i + 1) * ancho,
    n: 0,
  }));
  for (const x of v) {
    const i = Math.min(n - 1, Math.floor((x - min) / ancho));
    const caja = cajas[i];
    if (caja) caja.n += 1;
  }
  return { cajas, total: v.length };
}

export function numero(x: number | null | undefined, decimales = 2): string {
  return x === null || x === undefined || !Number.isFinite(x)
    ? "—"
    : x.toLocaleString("es-ES", {
        minimumFractionDigits: decimales,
        maximumFractionDigits: decimales,
      });
}
