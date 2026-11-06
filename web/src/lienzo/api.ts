/** Llamadas a la API de Forja (`api/app.py`) que usa el lienzo. */
import type { Compatibles, ErrorGrafo, Grafo, TipoNodo } from "./modelo";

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
};
