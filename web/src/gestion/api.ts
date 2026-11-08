/** Lo que leen y escriben las pantallas de proyectos, datos y ajustes (`api/app.py`). */
import { ErrorApi } from "../lienzo/api";
import type { Veredicto } from "../diseno";

async function leer<T>(ruta: string, init?: RequestInit): Promise<T> {
  const r = await fetch(ruta, init);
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

// --- proyectos ------------------------------------------------------------------------

export interface ResumenEstrategia {
  id: number;
  nombre: string;
  creada: string;
  versiones: number;
  ultima_version: { numero: number; hash: string; comentario: string; creada: string } | null;
  /** La N: pruebas registradas de la familia de su última versión (principio 9). */
  pruebas: number | null;
  resultados: number;
  ultimo_resultado: { carpeta: string; creado: string; tipo: string } | null;
  validacion: {
    carpeta: string;
    creado: string;
    veredicto?: string | null;
    simbolo?: string | null;
    examen?: string | null;
  } | null;
  ultima_actividad: string;
}

export interface ResumenProyecto {
  id: number;
  nombre: string;
  creado: string;
  estrategias: ResumenEstrategia[];
}

export interface Importacion {
  proyecto: { id: number; nombre: string; creado: string };
  estrategias: number;
  versiones: number;
  resultados_copiados: string[];
  resultados_existentes: string[];
  pruebas_en_origen: Record<string, number | null>;
  aviso: string;
}

// --- datos ----------------------------------------------------------------------------

export interface DatasetCatalogo {
  dataset_id: string;
  fuente: string;
  timeframes: string[];
  desde: string;
  hasta: string;
  filas: number;
  creado: string;
  nota: string | null;
  padre: string | null;
}

export interface SimboloCatalogo {
  simbolo: string;
  clase: string | null;
  ficha: boolean;
  corte: string | null;
  aperturas_holdout: number;
  datasets: DatasetCatalogo[];
}

/** El reporte de `core/data/calidad.py`, tal cual (más lo que añade cada importador). */
export interface Calidad {
  filas?: number;
  desde?: string;
  hasta?: string;
  cobertura_pct?: number | null;
  huecos?: {
    numero: number;
    barras_que_faltan: number;
    mayores: { desde: string; barras: number }[];
  };
  huecos_largos?: { numero: number; desde: string[] };
  cortes_entre_dias?: number;
  ohlc_incoherente?: { numero: number; ejemplos: string[] };
  precios_cero?: { numero: number; ejemplos: string[] };
  saltos_anomalos?: { numero: number; umbral_sigmas: number; ejemplos: string[] };
  ask_incoherente?: { numero: number; ejemplos: string[] };
  barras_fin_de_semana?: number;
  spread_medio_por_hora?: Record<string, number | null>;
  spread_unidad?: string;
  [otro: string]: unknown;
}

export interface Particion {
  dataset_id: string;
  fuente: string;
  timeframe: string;
  nota: string | null;
  barras_antes_del_corte: number;
  barras_holdout: number;
  calidad: Calidad | null;
}

export interface DetalleSimbolo {
  simbolo: string;
  ficha: (Record<string, unknown> & { hash: string }) | null;
  corte: string | null;
  aperturas_holdout: number;
  particiones: Particion[];
}

export interface MercadoDescarga {
  simbolo: string;
  fuente: "dukascopy" | "binance";
  clase: string;
  prioridad: 1 | 2 | 3;
  descripcion: string;
  desde: string;
  descargado: boolean;
}

export interface Descarga {
  cuando: string;
  simbolo: string;
  fuente: string;
  dataset_id: string;
  ya_existia: boolean;
  filas: number;
  desde: string;
  hasta: string;
  corte: string;
  segundos: number;
  alertas: string[];
}

export interface EstadoRegimen {
  estado: string;
  barras: number;
  pct: number;
  rachas: number;
  duracion_media: number | null;
  duracion_mediana: number | null;
  hurst_medio: number | null;
  entropia: number | null;
  retorno_medio: number | null;
  volatilidad: number | null;
}

/** El analizador de regímenes (`core/regime/analizador.py`), con las barras antes del corte. */
export interface AnalisisRegimen {
  simbolo: string;
  tf: string;
  estados: string[];
  estado_al_corte: string | null;
  barras_con_datos: number;
  por_estado: EstadoRegimen[];
  transicion: (number | null)[][];
  transicion_cambios: (number | null)[][];
  prob_cambio: Record<string, (number | null)[]>;
  actual: { estado: string; barras: number; fatiga: number | null } | null;
  aviso: string;
}

// --- ajustes --------------------------------------------------------------------------

export type ModoSlippage = "spread" | "fijo" | "aleatorio" | "atr";

export interface Ajustes {
  version: 1;
  ruta_mt5: string | null;
  slippage: ModoSlippage;
  slippage_valor: number | null;
  capital: number;
}

export interface EstadoAjustes {
  ajustes: Ajustes;
  error: string | null;
  mt5: {
    ruta: string;
    origen: "entorno" | "ajustes" | "por_defecto";
    terminal: boolean;
    metaeditor: boolean;
  };
  slippage_por_defecto: Record<ModoSlippage, number>;
  costes_por_clase: {
    estado: "propuesta" | "aprobada";
    clases: Record<string, Record<string, unknown>>;
  };
}

export const gestion = {
  resumen: () => leer<ResumenProyecto[]>("/api/proyectos/resumen"),
  urlZip: (proyecto: number, conResultados: boolean) =>
    `/api/proyectos/${proyecto}/zip${conResultados ? "?resultados=true" : ""}`,
  importar: (zip: Blob, nombre?: string) =>
    leer<Importacion>(
      `/api/proyectos/importar${nombre ? `?nombre=${encodeURIComponent(nombre)}` : ""}`,
      { method: "POST", headers: { "Content-Type": "application/zip" }, body: zip },
    ),
  catalogo: () => leer<SimboloCatalogo[]>("/api/datos/catalogo"),
  simbolo: (s: string) => leer<DetalleSimbolo>(`/api/datos/simbolos/${encodeURIComponent(s)}`),
  regimen: (s: string, tf: string) =>
    leer<AnalisisRegimen>(`/api/datos/simbolos/${encodeURIComponent(s)}/regimen?tf=${tf}`),
  mercados: () => leer<MercadoDescarga[]>("/api/datos/mercados"),
  descargas: () => leer<Descarga[]>("/api/datos/descargas"),
  ajustes: () => leer<EstadoAjustes>("/api/ajustes"),
  guardarAjustes: (a: Ajustes) =>
    leer<EstadoAjustes>("/api/ajustes", {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(a),
    }),
};

/** El veredicto de una validación, si es uno de los cuatro que conoce la insignia. */
export function comoVeredicto(v: string | null | undefined): Veredicto | null {
  const limpio = (v ?? "").normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();
  return (
    (["robusto", "moderado", "fragil", "rechazado"] as const).find((x) => x === limpio) ?? null
  );
}
