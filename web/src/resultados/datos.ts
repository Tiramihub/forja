/** Lo que leen las pantallas de resultados: los ficheros que deja cada comando en
 * `resultados/` del almacén, servidos tal cual por la API (`/api/resultados/...`). */
import { useQuery } from "@tanstack/react-query";

export type TipoResultado =
  | "backtest"
  | "optimizacion"
  | "validacion"
  | "lote"
  | "estres"
  | "exportacion"
  | "paridad"
  | "quantlab"
  | "inversa"
  | "mercado"
  | "escaner"
  | "propfirm"
  | "portafolio"
  | "vigilancia"
  | "genoma"
  | "multiregimen"
  | "campana"
  | "binarias"
  | "binaria"
  | "seguimiento"
  | "broker"
  | "fondeo"
  | "cartera_fondeo";

/** El tipo por el nombre de la carpeta, que pone el núcleo (`opt-…`, `validacion-…`…). */
export function tipoDeCarpeta(ruta: string): TipoResultado {
  const nombre = ruta.split("/").filter(Boolean).at(-1) ?? "";
  if (nombre.startsWith("opt-")) return "optimizacion";
  if (nombre.startsWith("validacion-")) return "validacion";
  if (nombre.startsWith("lote-")) return "lote";
  if (nombre.startsWith("estres-")) return "estres";
  if (nombre.startsWith("ea-")) return "exportacion";
  if (nombre.startsWith("paridad-")) return "paridad";
  if (nombre.startsWith("quantlab-")) return "quantlab";
  if (nombre.startsWith("inversa-")) return "inversa";
  if (nombre.startsWith("mercado-")) return "mercado";
  if (nombre.startsWith("escaner-")) return "escaner";
  if (nombre.startsWith("propfirm-")) return "propfirm";
  if (nombre.startsWith("portafolio-")) return "portafolio";
  if (nombre.startsWith("vigilancia-")) return "vigilancia";
  if (nombre.startsWith("genoma-")) return "genoma";
  if (nombre.startsWith("multiregimen-")) return "multiregimen";
  if (nombre.startsWith("campana-")) return "campana";
  if (nombre.startsWith("binarias-")) return "binarias";
  if (nombre.startsWith("binaria-")) return "binaria";
  if (nombre.startsWith("seguimiento-")) return "seguimiento";
  if (nombre.startsWith("broker-")) return "broker";
  if (nombre.startsWith("fondeo-")) return "fondeo";
  if (nombre.startsWith("cartera-")) return "cartera_fondeo";
  return "backtest";
}

export const NOMBRE_TIPO: Record<TipoResultado, string> = {
  backtest: "Backtest",
  optimizacion: "Optimización",
  validacion: "Validación",
  lote: "Validación en lote",
  estres: "Estrés (Vision Lab)",
  exportacion: "Exportación",
  paridad: "Paridad",
  quantlab: "Quant Lab",
  inversa: "Ingeniería inversa",
  mercado: "Análisis de mercado",
  escaner: "Escáner",
  propfirm: "Prop firm",
  portafolio: "Portafolio",
  vigilancia: "Watchdog",
  genoma: "GenomeLab",
  multiregimen: "Multi-régimen",
  campana: "Campaña",
  binarias: "Campaña binaria",
  binaria: "Binaria",
  seguimiento: "Seguimiento hacia delante",
  broker: "Historial del bróker",
  fondeo: "Fondeo",
  cartera_fondeo: "Cartera para el challenge",
};

export interface Manifiesto {
  forja_version: string;
  motor_version: string;
  creado: string;
  estrategia: { hash_logica: string; hash_completo: string; ruta: string };
  dataset: { dataset_id: string; simbolo: string; timeframe: string; desde: string; hasta: string };
  costes: { hash: string; spread: string; comision: string; swap: string; slippage: string };
  params: Record<string, unknown>;
  semilla: number;
  comando: string;
  prueba_id?: number | null;
  argumentos: string[];
}

export interface Carpeta {
  carpeta: string;
  ficheros: { nombre: string; bytes: number }[];
  manifiesto: Manifiesto | null;
  pruebas_familia: number | null;
  /** Las versiones guardadas con la lógica de la estrategia lanzada (la API las liga). */
  versiones?: { estrategia: number; numero: number; nombre: string; proyecto_id: number }[];
  /** Copiado de otro almacén al importar un proyecto: su corte del holdout puede ser otro. */
  importado?: boolean;
}

/** Un Parquet servido por la API: columnas y filas (con infinito y NaN como null). */
export interface Tabla<T = Record<string, unknown>> {
  columnas: string[];
  filas: T[];
  total: number;
  recortado: boolean;
}

export function urlFichero(ruta: string): string {
  return `/api/resultados/fichero?ruta=${encodeURIComponent(ruta)}`;
}

async function leer<T>(url: string): Promise<T> {
  const r = await fetch(url);
  if (!r.ok) {
    let detalle = `la API respondió ${r.status}`;
    try {
      const d = ((await r.json()) as { detail?: unknown }).detail;
      if (typeof d === "string") detalle = d;
    } catch {
      /* sin cuerpo JSON */
    }
    throw new Error(detalle);
  }
  return (await r.json()) as T;
}

export function useCarpeta(ruta: string | null) {
  return useQuery({
    queryKey: ["resultado", ruta],
    queryFn: () => leer<Carpeta>(`/api/resultados/carpeta?ruta=${encodeURIComponent(ruta ?? "")}`),
    enabled: !!ruta,
    staleTime: Infinity,
  });
}

/** Un fichero JSON o Parquet de la carpeta (`nombre`, p. ej. "metricas.json"). Los resultados
 * no cambian una vez escritos, así que no se vuelven a pedir. */
export function useFichero<T>(carpeta: string | null, nombre: string, activo = true) {
  return useQuery({
    queryKey: ["fichero", carpeta, nombre],
    queryFn: () => leer<T>(urlFichero(`${carpeta}/${nombre}`)),
    enabled: !!carpeta && activo,
    staleTime: Infinity,
  });
}

export function tiene(c: Carpeta | undefined, nombre: string): boolean {
  return !!c?.ficheros.some((f) => f.nombre === nombre);
}

/** Sin costes: el rojo permanente del principio 6. */
export function sinCostes(m: Manifiesto | null | undefined): boolean {
  return m?.costes.spread === "sin costes";
}

/** La versión guardada de la que sale un resultado, por la ruta de su estrategia
 * (`estrategias/e<id>/v<n>.json` del almacén, que escribe la API al lanzar el trabajo). */
export function versionDeRuta(ruta: string): { estrategia: number; numero: number } | null {
  const m = /estrategias[\\/]e(\d+)[\\/]v(\d+)\.json$/.exec(ruta);
  return m ? { estrategia: Number(m[1]), numero: Number(m[2]) } : null;
}
