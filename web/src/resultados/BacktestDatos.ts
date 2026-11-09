/** De los ficheros de un backtest (`metricas.json`, `operaciones.parquet`, `retornos.parquet`) a lo
 * que dibujan las pestañas del Runner.
 *
 * Aquí no se calcula ninguna métrica nueva: las cifras vienen de `metricas.json`. Lo único que se
 * hace es preparar series para dibujar (muestrear, ordenar, agrupar en columnas de un histograma),
 * igual que el reporte HTML (`core/reportes/html.py`), que es la referencia.
 */

export type Nulo<T> = T | null;

export interface Metricas {
  rentabilidad: {
    beneficio_neto: number;
    retorno_total_pct: number;
    cagr_pct: Nulo<number>;
    por_anio: Record<string, number>;
    por_mes: Record<string, number>;
  };
  riesgo: Record<string, Nulo<number>>;
  ratios: Record<string, Nulo<number | string>>;
  operaciones: Record<string, Nulo<number>>;
  estabilidad: Record<string, Nulo<number>>;
  distribucion: Record<string, Nulo<number>>;
  desgloses: {
    por_dia_semana?: Record<string, number>;
    por_hora_broker?: Record<string, number>;
    mapa_dia_hora?: number[][];
    por_direccion?: Record<string, { numero: number; neto: number }>;
  };
  mae_mfe: {
    mae_percentiles?: Record<string, number>;
    mfe_percentiles?: Record<string, number>;
    suma_mfe_entre_suma_mae?: Nulo<number>;
    eficiencia_mfe_pct?: Nulo<number>;
  };
}

/** Una fila de `operaciones.parquet` (ver `_tabla_operaciones` en `core/engine/motor.py`). */
export interface Operacion {
  orden: string;
  direccion: number;
  lotes: Nulo<number>;
  entrada_ts: number;
  salida_ts: number;
  precio_entrada: Nulo<number>;
  precio_salida: Nulo<number>;
  motivo: string;
  bruto: Nulo<number>;
  comision: Nulo<number>;
  swap: Nulo<number>;
  neto: number;
  mae: Nulo<number>;
  mfe: Nulo<number>;
  noches: Nulo<number>;
  r: Nulo<number>;
  regimen: Nulo<string>;
}

export interface PuntoCurva {
  ts: number;
  equity: number;
}

export type Serie = [number, number][];

const DIAS = ["lunes", "martes", "miercoles", "jueves", "viernes", "sabado", "domingo"] as const;
export const NOMBRE_DIA: Record<(typeof DIAS)[number], string> = {
  lunes: "lunes",
  martes: "martes",
  miercoles: "miércoles",
  jueves: "jueves",
  viernes: "viernes",
  sabado: "sábado",
  domingo: "domingo",
};
export const ORDEN_DIAS = DIAS.map((d) => NOMBRE_DIA[d]);

const FORMATO = new Map<number, Intl.NumberFormat>();

/** Número a la española («1 234,50»); null, NaN e infinito, en raya o ∞. Como `_numero` del reporte. */
export function numero(v: unknown, dec = 2): string {
  if (typeof v !== "number") return v === null || v === undefined ? "—" : String(v);
  if (Number.isNaN(v)) return "—";
  if (!Number.isFinite(v)) return v > 0 ? "∞" : "—";
  let f = FORMATO.get(dec);
  if (!f) {
    f = new Intl.NumberFormat("es-ES", {
      minimumFractionDigits: dec,
      maximumFractionDigits: dec,
      useGrouping: false,
    });
    FORMATO.set(dec, f);
  }
  // Miles separados por un espacio, como en el reporte HTML.
  const [entera = "", decimales] = f.format(v).split(",");
  const miles = entera.replace(/\B(?=(\d{3})+(?!\d))/g, " ");
  return decimales === undefined ? miles : `${miles},${decimales}`;
}

/** Etiqueta legible de un nombre de campo del JSON («max_dd_pct» → «max dd pct»). */
export function etiqueta(clave: string): string {
  return clave.replace(/_/g, " ");
}

/** Los campos escalares de un grupo de métricas (los anidados se enseñan aparte). */
export function escalares(grupo: Record<string, unknown>): [string, number | string | null][] {
  const salida: [string, number | string | null][] = [];
  for (const [k, v] of Object.entries(grupo)) {
    if (v === null || typeof v === "number" || typeof v === "string") salida.push([k, v]);
  }
  return salida;
}

/** ns UTC a milisegundos (los ns no caben exactos en un número de JS, los ms sí). */
export function aMs(ns: number): number {
  return Math.floor(ns / 1e6);
}

export function aSegundos(ns: number): number {
  return Math.floor(ns / 1e9);
}

export function iso(ns: number): string {
  return new Date(aMs(ns)).toISOString().slice(0, 16).replace("T", " ");
}

/** Reduce una serie a como mucho `max` puntos, conservando el primero y el último. */
export function muestrear<T>(v: T[], max = 4000): T[] {
  if (v.length <= max) return v;
  const paso = Math.ceil(v.length / max);
  const salida: T[] = [];
  for (let i = 0; i < v.length; i += paso) salida.push(v[i] as T);
  const ultimo = v[v.length - 1] as T;
  if (salida[salida.length - 1] !== ultimo) salida.push(ultimo);
  return salida;
}

/** Curva de capital en [ms, valor], de `retornos.parquet`. */
export function curvaEquity(filas: PuntoCurva[]): Serie {
  return muestrear(filas.map((f) => [aMs(f.ts), f.equity] as [number, number]));
}

/** Caída desde el máximo previo, en %; la misma cuenta que hace el reporte para dibujarla. */
export function curvaDrawdown(filas: PuntoCurva[]): Serie {
  let pico = -Infinity;
  const todo: Serie = filas.map((f) => {
    pico = Math.max(pico, f.equity);
    return [aMs(f.ts), pico > 0 ? ((f.equity - pico) / pico) * 100 : 0];
  });
  return muestrear(todo);
}

/** Beneficio por año ordenado, para las barras. */
export function porPeriodo(d: Record<string, number> | undefined): [string, number][] {
  return Object.entries(d ?? {}).sort(([a], [b]) => a.localeCompare(b));
}

/** Celdas [hora, día, neto] del mapa día × hora (una matriz de 7 filas por 24 columnas). */
export function celdasMapa(mapa: number[][] | undefined): [number, number, number][] {
  const celdas: [number, number, number][] = [];
  (mapa ?? []).forEach((fila, dia) => fila.forEach((v, hora) => celdas.push([hora, dia, v])));
  return celdas;
}

export interface Columna {
  desde: number;
  hasta: number;
  n: number;
}

/** Histograma del neto por operación, en `cajas` columnas iguales. */
export function histograma(valores: number[], cajas = 30): Columna[] {
  const v = valores.filter(Number.isFinite);
  if (!v.length) return [];
  const min = Math.min(...v);
  const max = Math.max(...v);
  if (min === max) return [{ desde: min, hasta: max, n: v.length }];
  const ancho = (max - min) / cajas;
  const cols: Columna[] = Array.from({ length: cajas }, (_, i) => ({
    desde: min + i * ancho,
    hasta: min + (i + 1) * ancho,
    n: 0,
  }));
  for (const x of v) {
    const i = Math.min(cajas - 1, Math.floor((x - min) / ancho));
    (cols[i] as Columna).n += 1;
  }
  return cols;
}

export interface PuntoMaeMfe {
  mae: number;
  mfe: number;
  gana: boolean;
}

/** Puntos MAE frente a MFE (hasta 5000, como el reporte). */
export function puntosMaeMfe(ops: Operacion[]): PuntoMaeMfe[] {
  return ops
    .slice(0, 5000)
    .filter((o) => typeof o.mae === "number" && typeof o.mfe === "number")
    .map((o) => ({
      mae: o.mae as number,
      mfe: o.mfe as number,
      gana: o.neto > 0,
    }));
}

export interface Marca {
  time: number;
  position: "aboveBar" | "belowBar";
  shape: "arrowUp" | "arrowDown" | "circle";
  color: string;
  text?: string;
}

export interface Colores {
  largo: string;
  corto: string;
  gana: string;
  pierde: string;
}

/** Marcas de entrada (flecha según la dirección) y de salida (círculo, verde o rojo según el
 * neto) de las operaciones que caen dentro de [desde, hasta] segundos. Ordenadas por tiempo. */
export function marcasOperaciones(
  ops: Operacion[],
  colores: Colores,
  desde = -Infinity,
  hasta = Infinity,
): Marca[] {
  const marcas: Marca[] = [];
  for (const o of ops) {
    const e = aSegundos(o.entrada_ts);
    const s = aSegundos(o.salida_ts);
    const largo = o.direccion > 0;
    if (e >= desde && e <= hasta) {
      marcas.push({
        time: e,
        position: largo ? "belowBar" : "aboveBar",
        shape: largo ? "arrowUp" : "arrowDown",
        color: largo ? colores.largo : colores.corto,
      });
    }
    if (s >= desde && s <= hasta) {
      marcas.push({
        time: s,
        position: largo ? "aboveBar" : "belowBar",
        shape: "circle",
        color: o.neto > 0 ? colores.gana : colores.pierde,
      });
    }
  }
  return marcas.sort((a, b) => a.time - b.time);
}

/** Cuántas filas de la tabla de operaciones se enseñan de una vez. */
export const FILAS_POR_PAGINA = 100;

export function pagina<T>(filas: T[], n: number, por = FILAS_POR_PAGINA): T[] {
  return filas.slice(n * por, (n + 1) * por);
}

export function totalPaginas(total: number, por = FILAS_POR_PAGINA): number {
  return Math.max(1, Math.ceil(total / por));
}

/** El informe sin operaciones no tiene nada que dibujar en las pestañas que las usan. */
export function hayOperaciones(m: Metricas | undefined): boolean {
  return (m?.operaciones.numero ?? 0) > 0;
}


export const NOMBRE_REGIMEN: Record<string, string> = {
  tendencia_alcista: "Tendencia alcista",
  tendencia_bajista: "Tendencia bajista",
  rango_tranquilo: "Rango tranquilo",
  rango_volatil: "Rango volátil",
  choque: "Choque",
  reversivo: "Reversivo",
  paseo_aleatorio: "Paseo aleatorio",
};

/** Las operaciones agrupadas por el régimen al entrar, de más a menos operaciones. */
export function porRegimen(ops: Operacion[]) {
  const grupos = new Map<string, Operacion[]>();
  for (const o of ops) {
    if (!o.regimen) continue;
    grupos.set(o.regimen, [...(grupos.get(o.regimen) ?? []), o]);
  }
  return [...grupos.entries()]
    .map(([r, xs]) => {
      const neto = xs.reduce((s, o) => s + o.neto, 0);
      return {
        regimen: r,
        nombre: NOMBRE_REGIMEN[r] ?? r,
        n: xs.length,
        ganadoras: (100 * xs.filter((o) => o.neto > 0).length) / xs.length,
        neto,
        medio: neto / xs.length,
      };
    })
    .sort((a, b) => b.n - a.n || a.regimen.localeCompare(b.regimen));
}
