/** Biblioteca, asistente y Blueprint (`api/app.py`, paso 8 de la fase 4). */
import { ErrorApi, type HuellaBot } from "../lienzo/api";
import type { Grafo } from "../lienzo/modelo";

async function pedir<T>(ruta: string, cuerpo?: unknown): Promise<T> {
  const r = await fetch(ruta, {
    method: cuerpo === undefined ? "GET" : "POST",
    headers: cuerpo === undefined ? undefined : { "Content-Type": "application/json" },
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

export type Familia =
  "cruce_medias" | "ruptura_donchian" | "reversion_rsi_bollinger" | "supertrend" | "ruptura_sesion";

export type Dia = "lunes" | "martes" | "miercoles" | "jueves" | "viernes";

export interface Entrada {
  familia: Familia;
  media: "sma" | "ema" | "smma" | "lwma";
  rapida: number;
  lenta: number;
  barras: number;
  rsi: number;
  extremo: number;
  bandas: number;
  desviaciones: number;
  st_periodo: number;
  st_multiplicador: number;
}

export interface Exclusiones {
  dias: Dia[];
  desde_hora: number;
  hasta_hora: number;
  volatilidad: "todas" | "solo_alta" | "solo_baja";
  adx_minimo: number | null;
}

export interface Blueprint {
  modo: "guiado" | "avanzado";
  nombre: string;
  simbolo: string;
  timeframe: string;
  lados: "largo" | "corto" | "ambos";
  entrada: Entrada;
  corto: Entrada | null;
  exclusiones: Exclusiones;
  stop_atr: number;
  objetivo_r: number | null;
  trailing_atr: number | null;
  breakeven_r: number | null;
  tiempo: "no" | "barras" | "fin_dia";
  tiempo_barras: number;
  cierre_viernes: boolean;
  riesgo: "porcentaje" | "lote_fijo" | "dinero";
  riesgo_valor: number;
}

export interface Pregunta {
  texto: string;
  estado: "si" | "no" | "pendiente";
  detalle: string;
}

export interface PlantillaResumen {
  id: string;
  nombre: string;
  descripcion: string;
  origen: "base" | "referencia" | "fondeo";
  perfil: string;
  timeframe: string;
  simbolo: string | null;
  estilo: string;
  nodos: number;
  reporte: Record<string, string | null> | null;
  hurst?: number | null;
  compatibilidad?: HuellaBot["compatibilidad"];
  /** El régimen del activo al corte del holdout y si la plantilla va con él. */
  regimen?: string | null;
  compat_regimen?: HuellaBot["compatibilidad"];
}

export interface CapaReporte {
  nombre: string;
  estado: string;
  explicacion: string;
}

export interface ReporteSintetico {
  plantilla: string;
  simbolo: string;
  series: Record<
    string,
    { veredicto?: string; explicacion?: string; capas?: CapaReporte[]; error?: string }
  >;
  datos: string;
  registro: string;
  motor: string;
  escrito: string;
  aviso: string;
}

export interface PlantillaDetalle {
  id: string;
  nombre: string;
  descripcion: string;
  origen: string;
  grafo: Grafo;
  blueprint: Blueprint | null;
  reporte: ReporteSintetico | null;
  huella: HuellaBot;
}

export interface Propuesta {
  plantilla: string;
  motivo: string;
  hurst: number | null;
  blueprint: Blueprint;
  grafo: Grafo;
  lista_de_control: Pregunta[];
}

export interface Creada {
  estrategia: { id: number; nombre: string };
  version: { numero: number };
}

export const biblioteca = {
  lista: (simbolo?: string) =>
    pedir<PlantillaResumen[]>(
      `/api/biblioteca${simbolo ? `?simbolo=${encodeURIComponent(simbolo)}` : ""}`,
    ),
  detalle: (id: string, simbolo?: string) =>
    pedir<PlantillaDetalle>(
      `/api/biblioteca/${encodeURIComponent(id)}${simbolo ? `?simbolo=${encodeURIComponent(simbolo)}` : ""}`,
    ),
  usar: (id: string, proyecto: number, nombre?: string) =>
    pedir<Creada>(`/api/biblioteca/${encodeURIComponent(id)}/usar`, { proyecto, nombre }),
  asistente: (estilo: string, simbolo: string, riesgo: string) =>
    pedir<Propuesta>("/api/asistente", { estilo, simbolo, riesgo }),
  grafo: (bp: Blueprint) =>
    pedir<{ grafo: Grafo; lista_de_control: Pregunta[] }>("/api/blueprint/grafo", bp),
  guardar: (proyecto: number, bp: Blueprint) =>
    pedir<Creada>("/api/blueprint/guardar", { proyecto, blueprint: bp }),
};
