/** Del grafo a los nodos y cables de React Flow. Es una vista: nunca se convierte de vuelta. */
import type { Edge, Node } from "@xyflow/react";
import type { TipoPuerto } from "../diseno";
import { CATEGORIA_FUENTE, type Catalogo } from "./catalogo";
import { fuentesUsadas, resolver } from "./edicion";
import type { ErrorGrafo, Grafo, NodoGrafo, TipoNodo } from "./modelo";

/** Las fuentes de sistema no son nodos del grafo: en el lienzo llevan este prefijo. */
export const PREFIJO_FUENTE = "fuente:";
export const ANCHO_NODO = 112;
export const ALTO_NODO = 130;

export type Marca = "anadido" | "cambiado";

export interface PuertoVista {
  nombre: string;
  tipo: TipoPuerto;
  opcional: boolean;
  conectado: boolean;
}

export interface DatosNodo extends Record<string, unknown> {
  id: string;
  tipo: TipoNodo;
  nodo: NodoGrafo | null; // null en una fuente de sistema
  entradas: PuertoVista[];
  salidas: PuertoVista[];
  errores: ErrorGrafo[];
  marca?: Marca;
  soloLectura: boolean;
}

export interface DatosCable extends Record<string, unknown> {
  tipo: TipoPuerto;
  destino: string;
  entrada: string;
}

export type NodoVista = Node<DatosNodo, "forja">;
export type CableVista = Edge<DatosCable>;

export function idVista(nodo: string, fuente: boolean): string {
  return fuente ? `${PREFIJO_FUENTE}${nodo}` : nodo;
}

export function esFuente(idVistaNodo: string): boolean {
  return idVistaNodo.startsWith(PREFIJO_FUENTE);
}

export function nodoDeVista(idVistaNodo: string): string {
  return esFuente(idVistaNodo) ? idVistaNodo.slice(PREFIJO_FUENTE.length) : idVistaNodo;
}

export function idCable(origen: string, puerto: string, destino: string, entrada: string): string {
  return `${origen}.${puerto}>${destino}.${entrada}`;
}

/** Donde va una fuente sin posición guardada: a la izquierda de los nodos que la usan. */
export function posicionFuente(grafo: Grafo, fuente: string): [number, number] {
  const usan = grafo.nodos.filter((n) =>
    Object.values(n.entradas ?? {}).some((r) => r.split(".")[0] === fuente),
  );
  const pos = usan.map((n) => n.posicion).filter((p): p is [number, number] => !!p);
  if (!pos.length) return [0, 0];
  const x = Math.min(...pos.map((p) => p[0])) - ANCHO_NODO - 80;
  const y = pos.reduce((s, p) => s + p[1], 0) / pos.length;
  return [Math.round(x), Math.round(y)];
}

export interface OpcionesVista {
  errores?: ErrorGrafo[];
  /** Posiciones de las fuentes en el lienzo (no se guardan en el grafo). */
  posFuentes?: Record<string, [number, number]>;
  /** Fuentes que se ven aunque nada las use todavía (recién sacadas de la paleta). */
  fuentesSueltas?: string[];
  marcas?: Record<string, Marca>;
  soloLectura?: boolean;
}

export function aVista(
  grafo: Grafo,
  cat: Catalogo,
  op: OpcionesVista = {},
): { nodos: NodoVista[]; cables: CableVista[] } {
  const errores = op.errores ?? [];
  const soloLectura = op.soloLectura ?? false;
  const cables: CableVista[] = [];
  const conectadas = new Set<string>(); // "vista.puerto" de las salidas con cable
  const entradasDe = (n: NodoGrafo): PuertoVista[] => {
    const tn = cat.buscar(n.tipo);
    const lista = tn
      ? cat.entradas(tn)
      : Object.keys(n.entradas ?? {}).map((nombre) => ({
          nombre,
          tipo: "serie" as TipoPuerto,
          opcional: false,
        }));
    return lista.map((e) => ({ ...e, conectado: n.entradas?.[e.nombre] !== undefined }));
  };
  for (const n of grafo.nodos) {
    const validas = new Set(entradasDe(n).map((e) => e.nombre));
    for (const [entrada, ref] of Object.entries(n.entradas ?? {})) {
      const o = resolver(ref, grafo, cat);
      // Referencia rota o entrada que el tipo no tiene: no hay cable; lo marca la validación.
      if (!o || !validas.has(entrada)) continue;
      const origen = idVista(o.nodo, o.fuente);
      conectadas.add(`${origen}.${o.puerto}`);
      cables.push({
        id: idCable(origen, o.puerto, n.id, entrada),
        source: origen,
        sourceHandle: o.puerto,
        target: n.id,
        targetHandle: entrada,
        data: { tipo: o.tipo, destino: n.id, entrada },
        style: { stroke: `var(--puerto-${o.tipo})` },
        deletable: !soloLectura,
      });
    }
  }
  const salidas = (tn: TipoNodo, vista: string): PuertoVista[] =>
    Object.entries(tn.salidas).map(([nombre, tipo]) => ({
      nombre,
      tipo,
      opcional: false,
      conectado: conectadas.has(`${vista}.${nombre}`),
    }));

  const nodos: NodoVista[] = [];
  grafo.nodos.forEach((n, i) => {
    const tn = cat.buscar(n.tipo) ?? tipoDesconocido(n.tipo);
    const [x, y] = n.posicion ?? [(i % 5) * 180, Math.floor(i / 5) * 170];
    nodos.push({
      id: n.id,
      type: "forja",
      position: { x, y },
      deletable: !soloLectura,
      draggable: !soloLectura,
      data: {
        id: n.id,
        tipo: tn,
        nodo: n,
        entradas: entradasDe(n),
        salidas: salidas(tn, n.id),
        errores: errores.filter((e) => e.nodo === n.id),
        marca: op.marcas?.[n.id],
        soloLectura,
      },
    });
  });
  const fuentes = new Set([...fuentesUsadas(grafo, cat), ...(op.fuentesSueltas ?? [])]);
  for (const f of [...fuentes].sort()) {
    const tn = cat.fuente(f);
    if (!tn) continue;
    const vista = idVista(f, true);
    const [x, y] = op.posFuentes?.[f] ?? posicionFuente(grafo, f);
    nodos.push({
      id: vista,
      type: "forja",
      position: { x, y },
      deletable: false,
      draggable: !soloLectura,
      data: {
        id: f,
        tipo: tn,
        nodo: null,
        entradas: [],
        salidas: salidas(tn, vista),
        errores: [],
        soloLectura,
      },
    });
  }
  return { nodos, cables };
}

function tipoDesconocido(tipo: string): TipoNodo {
  return {
    tipo,
    categoria: tipo.split(".")[0] ?? CATEGORIA_FUENTE,
    entradas: {},
    entradas_opcionales: {},
    salidas: {},
    params: {},
    repinta: false,
    variante_confirmada: null,
    es_stop: false,
    requiere_stop: false,
    exportable: false,
    descripcion: "Tipo que no está en el catálogo (G02).",
  };
}
