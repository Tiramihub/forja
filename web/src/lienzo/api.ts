/** Llamadas a la API de Forja (`api/app.py`) que usa el lienzo. */
import type { Compatibles, ErrorGrafo, Grafo, Timeframe, TipoNodo } from "./modelo";

export class ErrorApi extends Error {
  constructor(
    readonly estado: number,
    readonly detalle: unknown,
  ) {
    super(typeof detalle === "string" ? detalle : `la API respondió ${estado}`);
  }

  /** Los errores G del grafo, si la API los devolvió (422 al guardar). */
  get errores(): ErrorGrafo[] {
    const d = this.detalle as { errores?: ErrorGrafo[] } | undefined;
    return Array.isArray(d?.errores) ? d.errores : [];
  }
}

async function pedir<T>(ruta: string, init?: RequestInit & { cuerpo?: unknown }): Promise<T> {
  const { cuerpo, ...resto } = init ?? {};
  const r = await fetch(ruta, {
    ...resto,
    method: resto.method ?? (cuerpo === undefined ? "GET" : "POST"),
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

export interface Proyecto {
  id: number;
  nombre: string;
  creado: string;
}

export interface Estrategia {
  id: number;
  proyecto_id: number;
  nombre: string;
  creada: string;
}

export interface Version {
  estrategia_id: number;
  numero: number;
  hash: string;
  comentario: string;
  creada: string;
}

export interface Cambio {
  nodo: string | null;
  campo: string;
  antes: unknown;
  despues: unknown;
}

export interface Diferencia {
  anadidos: string[];
  quitados: string[];
  cambiados: Cambio[];
  iguales: boolean;
}

export interface Validacion {
  valido: boolean;
  errores: ErrorGrafo[];
}

export interface Simbolo {
  simbolo: string;
  ficha: boolean;
}

/** Lo que piden la vista previa y el Flow Heatmap: el mercado llega cortado en el holdout. */
export interface PeticionLienzo {
  grafo: Grafo;
  simbolo: string;
  tf?: string;
  ventana?: number;
}

/** Solo señales, nunca resultados (ADR-0036). `ts` en ns UTC de apertura de cada barra. */
export interface VistaPrevia {
  ts: number[];
  o: number[];
  h: number[];
  l: number[];
  c: number[];
  senales: Record<string, number[]>;
  entradas: Record<string, number[]>;
  corte_holdout: string;
  aviso: string;
}

export interface CableFlujo {
  origen: string;
  destino: string;
  pct: number;
  barras: number;
}

export interface DiagnosticoY {
  nodo: string;
  entradas: Record<string, string>;
  apaga_sola: Record<string, number>;
  bloquea: string;
}

export interface FlujoSenales {
  cables: CableFlujo[];
  diagnostico: DiagnosticoY[];
  ordenes: { orden: string; senales: number; pct: number }[];
  barras: number;
  corte_holdout: string;
}

export interface SaludGrafo {
  /** La N: pruebas registradas de la familia de este grafo (principio 9); null si no es válido. */
  pruebas: number | null;
  salud: { pct: number; comprobaciones: number; fallos: ErrorGrafo[] };
  riesgo: { pct: number | null; por_orden: Record<string, number | null> };
  estilo: "scalping" | "intradia" | "swing";
  regimen: string | null;
  regimen_aviso: string;
}

/** La huella del bot (`core/graph/huella.py`): no es un backtest. */
export interface HuellaBot {
  perfil: "tendencia" | "reversion" | "mixto" | "sin_perfil";
  votos: Record<string, string[]>;
  estilo: string;
  timeframe: string;
  hurst: number | null;
  perfil_activo: string | null;
  compatibilidad: "a_favor" | "en_contra" | "neutra" | "sin_lectura";
  explicacion: string;
  aviso: string;
  notas: string[];
  simbolo: string | null;
}

export type EstadoTrabajo =
  "en_cola" | "corriendo" | "cancelando" | "hecho" | "fallido" | "cancelado" | "interrumpido";

export const ESTADOS_FINALES: EstadoTrabajo[] = ["hecho", "fallido", "cancelado", "interrumpido"];

export interface Trabajo {
  id: string;
  tipo: string;
  opciones: Record<string, unknown>;
  estado: EstadoTrabajo;
  creado: string;
  empezado: string | null;
  terminado: string | null;
  avance: { etapa: string; paso: number; pasos: number; detalle: string; fraccion: number } | null;
  resultado: Record<string, unknown> | null;
  error: string | null;
}

export interface PedidoTrabajo {
  tipo: string;
  opciones: Record<string, unknown>;
  version?: { estrategia: number; numero: number };
}

/** La ruta de un fichero de resultados para abrirlo en el navegador (reporte HTML, código). */
/** Una operación del Copilot sobre el grafo (`copiloto/operaciones.py`). */
export interface OperacionCopiloto {
  op: "agregar_nodo" | "conectar" | "cambiar_parametro" | "eliminar" | "cambiar_grafo";
  nodo: string;
  tipo: string;
  entrada: string;
  origen: string;
  param: string;
  valor: string;
  entradas: { entrada: string; origen: string }[];
  params: { param: string; valor: string }[];
  motivo: string;
}

export type FuncionCopiloto = "editar" | "explicar" | "siguiente" | "auditar" | "informe";

/** Un turno del Chat Ingeniero. */
export interface TurnoChat {
  rol: "usuario" | "copiloto";
  texto: string;
}

export interface PropuestaCopiloto {
  conversacion: string;
  explicacion: string;
  operaciones: OperacionCopiloto[];
  /** El grafo con todas las operaciones (válido); null si no hay ninguna. */
  grafo: Grafo | null;
  proveedor: string;
  modelo: string;
  /** Respondió el modelo local (Ollama), de reserva: bastante más flojo. */
  local: boolean;
  intentos: number;
  segundos: number;
  avisos: string[];
  errores: string[];
  /** La auditoría fija, sin IA (solo al auditar). */
  reglas: ErrorGrafo[] | null;
}

/** Las cinco decisiones del Bot Legendario (ADR-0022). */
export interface PreguntasLegendario {
  estilo: "scalping" | "intradia" | "swing";
  mercado: string;
  tipo: "tendencia" | "reversion" | "ruptura" | "momentum" | "rango";
  timeframe: Timeframe;
  riesgo: "conservador" | "moderado" | "agresivo";
}

export interface InformeLegendario {
  titulo: string;
  idea: string;
  reglas: string[];
  por_que: string;
  indicadores: string[];
  riesgos: string[];
  fuentes: { titulo: string; url: string; aporta: string }[];
}

export interface ResultadoLegendario {
  conversacion: string;
  informe: InformeLegendario;
  aviso_idea: string;
  explicacion: string;
  operaciones: OperacionCopiloto[];
  grafo: Grafo | null;
  proveedor: string;
  modelo: string;
  local: boolean;
  segundos: number;
  avisos: string[];
  errores: string[];
}

/** Un EA importado (`core/mql/importar.py`): la vuelta completa o los patrones de un EA simple. */
export interface EaImportado {
  grafo: Grafo | null;
  origen: "forja" | "patrones" | "ninguno";
  avisos: string[];
  no_entendido: { numero: number; texto: string; motivo: string }[];
}

export interface EstadoCopiloto {
  claude_code: { instalado: boolean; modelo: string };
  ollama: { activo: boolean; modelo: string; instalado: boolean };
}

export function urlResultado(ruta: string): string {
  return `/api/resultados/fichero?ruta=${encodeURIComponent(ruta)}`;
}

export const api = {
  estado: () => pedir<{ forja: string; motor: string; aviso: string }>("/api/estado"),
  catalogo: () => pedir<TipoNodo[]>("/api/catalogo"),
  puertos: () => pedir<{ tipos: string[]; compatibles: Compatibles }>("/api/puertos"),
  validar: (grafo: Grafo, signal?: AbortSignal) =>
    pedir<Validacion>("/api/grafos/validar", { cuerpo: grafo, signal }),
  abrir: (datos: unknown) =>
    pedir<{ grafo: Grafo | null; errores: ErrorGrafo[] }>("/api/grafos/abrir", { cuerpo: datos }),
  proyectos: () => pedir<Proyecto[]>("/api/proyectos"),
  crearProyecto: (nombre: string) => pedir<Proyecto>("/api/proyectos", { cuerpo: { nombre } }),
  estrategias: (proyecto: number) => pedir<Estrategia[]>(`/api/proyectos/${proyecto}/estrategias`),
  crearEstrategia: (proyecto: number, nombre: string) =>
    pedir<Estrategia>(`/api/proyectos/${proyecto}/estrategias`, { cuerpo: { nombre } }),
  estrategia: (id: number) => pedir<Estrategia>(`/api/estrategias/${id}`),
  versiones: (estrategia: number) => pedir<Version[]>(`/api/estrategias/${estrategia}/versiones`),
  guardar: (estrategia: number, grafo: Grafo, comentario: string) =>
    pedir<Version>(`/api/estrategias/${estrategia}/versiones`, { cuerpo: { grafo, comentario } }),
  version: (estrategia: number, numero: number) =>
    pedir<Grafo>(`/api/estrategias/${estrategia}/versiones/${numero}`),
  diferencia: (estrategia: number, a: number, b: number) =>
    pedir<Diferencia>(`/api/estrategias/${estrategia}/diferencia?a=${a}&b=${b}`),
  simbolos: () => pedir<Simbolo[]>("/api/datos/simbolos"),
  vistaPrevia: (p: PeticionLienzo, signal?: AbortSignal) =>
    pedir<VistaPrevia>("/api/lienzo/vista-previa", { cuerpo: p, signal }),
  flujo: (p: PeticionLienzo, signal?: AbortSignal) =>
    pedir<FlujoSenales>("/api/lienzo/flujo", { cuerpo: p, signal }),
  salud: (grafo: Grafo, signal?: AbortSignal, simbolo: string | null = null) =>
    pedir<SaludGrafo>("/api/lienzo/salud", { cuerpo: { grafo, simbolo }, signal }),
  huella: (grafo: Grafo, simbolo: string | null, signal?: AbortSignal) =>
    pedir<HuellaBot>("/api/lienzo/huella", { cuerpo: { grafo, simbolo }, signal }),
  trabajos: (estrategia?: number) =>
    pedir<Trabajo[]>(`/api/trabajos${estrategia === undefined ? "" : `?estrategia=${estrategia}`}`),
  lanzar: (p: PedidoTrabajo) => pedir<Trabajo>("/api/trabajos", { cuerpo: p }),
  cancelar: (id: string) =>
    pedir<{ cancelado: boolean }>(`/api/trabajos/${id}/cancelar`, { method: "POST" }),
  repetir: (carpeta: string) => pedir<Trabajo>("/api/resultados/repetir", { cuerpo: { carpeta } }),
  estadoCopiloto: () => pedir<EstadoCopiloto>("/api/copiloto/estado"),
  proponer: (
    grafo: Grafo,
    mensaje: string,
    funcion: FuncionCopiloto,
    signal?: AbortSignal,
    simbolo: string | null = null,
    historial: TurnoChat[] = [],
  ) =>
    pedir<PropuestaCopiloto>("/api/copiloto/proponer", {
      cuerpo: { grafo, mensaje, funcion, simbolo, historial },
      signal,
    }),
  legendario: (preguntas: PreguntasLegendario, signal?: AbortSignal) =>
    pedir<ResultadoLegendario>("/api/copiloto/legendario", { cuerpo: preguntas, signal }),
  importarEa: (codigo: string, nombre: string) =>
    pedir<EaImportado>("/api/importar-ea", { cuerpo: { codigo, nombre } }),
  importarEaCopiloto: (codigo: string, nombre: string) =>
    pedir<{ grafo: Grafo | null; explicacion: string; avisos: string[]; errores: string[] }>(
      "/api/copiloto/importar-ea",
      { cuerpo: { codigo, nombre } },
    ),
  aplicarCopiloto: (grafo: Grafo, operaciones: OperacionCopiloto[], signal?: AbortSignal) =>
    pedir<{ grafo: Grafo | null; errores: ErrorGrafo[] }>("/api/copiloto/aplicar", {
      cuerpo: { grafo, operaciones },
      signal,
    }),
  aceptarCopiloto: (conversacion: string, indices: number[], grafo: Grafo) =>
    pedir<{ conversacion: string }>(`/api/copiloto/conversaciones/${conversacion}/aceptadas`, {
      cuerpo: { indices, grafo },
    }),
  puertosSenal: (grafo: Grafo) =>
    pedir<{ puertos: string[] }>("/api/quantlab/puertos", { cuerpo: { grafo } }),
};
