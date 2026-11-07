/** Del grafo a los nodos y cables de React Flow. Es una vista: nunca se convierte de vuelta. */
import type { Edge, Node } from "@xyflow/react";
import type { TipoPuerto } from "../diseno";
import { CATEGORIA_FUENTE, type Catalogo } from "./catalogo";
import { fuentesUsadas, grupos, notas, resolver } from "./edicion";
import type { ErrorGrafo, Grafo, Grupo, NodoGrafo, NotaLienzo, TipoNodo } from "./modelo";

/** Las fuentes de sistema no son nodos del grafo: en el lienzo llevan este prefijo. */
export const PREFIJO_FUENTE = "fuente:";
/** Los grupos (marco o macro-nodo plegado) y las notas del lienzo (ADR-0039). */
export const PREFIJO_GRUPO = "grupo:"; // el marco de un grupo abierto
export const PREFIJO_MACRO = "macro:"; // el macro-nodo de un grupo plegado
export const PREFIJO_NOTA = "nota:";
const MARGEN_GRUPO = 24;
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

export interface DatosNota extends Record<string, unknown> {
  nota: NotaLienzo;
  soloLectura: boolean;
}

export interface PuertoMacro {
  /** El handle del macro-nodo: `nodo.entrada` (dentro) o `origen.puerto` (salida de dentro). */
  handle: string;
  tipo: TipoPuerto;
  etiqueta: string;
}

export interface DatosGrupo extends Record<string, unknown> {
  grupo: Grupo;
  entradas: PuertoMacro[];
  salidas: PuertoMacro[];
  soloLectura: boolean;
}

export type NodoForja = Node<DatosNodo, "forja">;

export type NodoVista =
  NodoForja | Node<DatosNota, "nota"> | Node<DatosGrupo, "grupo"> | Node<DatosGrupo, "macro">;
export type CableVista = Edge<DatosCable>;

export function idVista(nodo: string, fuente: boolean): string {
  return fuente ? `${PREFIJO_FUENTE}${nodo}` : nodo;
}

export function esFuente(idVistaNodo: string): boolean {
  return idVistaNodo.startsWith(PREFIJO_FUENTE);
}

export function esGrupo(idVistaNodo: string): boolean {
  return idVistaNodo.startsWith(PREFIJO_GRUPO) || idVistaNodo.startsWith(PREFIJO_MACRO);
}

/** El id del grupo de un marco o de un macro-nodo. */
export function grupoDeVista(idVistaNodo: string): string {
  return idVistaNodo.slice(idVistaNodo.indexOf(":") + 1);
}

export function esNota(idVistaNodo: string): boolean {
  return idVistaNodo.startsWith(PREFIJO_NOTA);
}

/** Un nodo de vista que no es un nodo del grafo ni una fuente: marco, macro-nodo o nota. */
export function esDelLienzo(idVistaNodo: string): boolean {
  return esGrupo(idVistaNodo) || esNota(idVistaNodo);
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
  const posiciones = new Map<string, [number, number]>();
  grafo.nodos.forEach((n, i) => {
    posiciones.set(n.id, n.posicion ?? [(i % 5) * 180, Math.floor(i / 5) * 170]);
  });
  const plegadoDe = new Map<string, Grupo>();
  for (const g of grupos(grafo)) if (g.plegado) for (const id of g.nodos) plegadoDe.set(id, g);
  grafo.nodos.forEach((n) => {
    if (plegadoDe.has(n.id)) return; // dentro de un macro-nodo plegado
    const tn = cat.buscar(n.tipo) ?? tipoDesconocido(n.tipo);
    const [x, y] = posiciones.get(n.id) ?? [0, 0];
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
  return vistaDelLienzo(grafo, { nodos, cables }, posiciones, soloLectura);
}

/** Añade los grupos y las notas (ADR-0039): un marco detrás de los nodos de un grupo abierto, o
 * un macro-nodo en lugar de los de un grupo plegado, con los cables que cruzan su borde
 * redirigidos a él. Los cables de dentro de un grupo plegado no se dibujan. */
function vistaDelLienzo(
  grafo: Grafo,
  v: { nodos: NodoVista[]; cables: CableVista[] },
  posiciones: Map<string, [number, number]>,
  soloLectura: boolean,
): { nodos: NodoVista[]; cables: CableVista[] } {
  const marcos: NodoVista[] = [];
  let cables = v.cables;
  const nodos = [...v.nodos];
  for (const g of grupos(grafo)) {
    const vista = `${g.plegado ? PREFIJO_MACRO : PREFIJO_GRUPO}${g.id}`;
    const pos = g.nodos.map((id) => posiciones.get(id)).filter((p): p is [number, number] => !!p);
    if (!pos.length) continue;
    const x0 = Math.min(...pos.map((p) => p[0]));
    const y0 = Math.min(...pos.map((p) => p[1]));
    if (!g.plegado) {
      const x1 = Math.max(...pos.map((p) => p[0])) + ANCHO_NODO;
      const y1 = Math.max(...pos.map((p) => p[1])) + ALTO_NODO;
      marcos.push({
        id: vista,
        type: "grupo",
        position: { x: x0 - MARGEN_GRUPO, y: y0 - MARGEN_GRUPO - 18 },
        style: { width: x1 - x0 + 2 * MARGEN_GRUPO, height: y1 - y0 + 2 * MARGEN_GRUPO + 18 },
        zIndex: -1,
        draggable: false,
        deletable: !soloLectura,
        data: { grupo: g, entradas: [], salidas: [], soloLectura },
      });
      continue;
    }
    const dentro = new Set(g.nodos);
    const entradas: PuertoMacro[] = [];
    const salidasMacro: PuertoMacro[] = [];
    const vistos = new Set<string>();
    cables = cables.flatMap((c) => {
      const d = dentro.has(c.target);
      const o = dentro.has(c.source);
      if (d && o) return [];
      if (d) {
        const handle = `${c.target}.${c.targetHandle ?? ""}`;
        entradas.push({ handle, tipo: c.data?.tipo ?? "serie", etiqueta: handle });
        return [{ ...c, target: vista, targetHandle: handle }];
      }
      if (o) {
        const handle = `${c.source}.${c.sourceHandle ?? ""}`;
        if (!vistos.has(handle)) {
          vistos.add(handle);
          salidasMacro.push({ handle, tipo: c.data?.tipo ?? "serie", etiqueta: handle });
        }
        return [{ ...c, source: vista, sourceHandle: handle }];
      }
      return [c];
    });
    const [px, py] = g.posicion ?? [x0, y0];
    nodos.push({
      id: vista,
      type: "macro",
      position: { x: px, y: py },
      draggable: !soloLectura,
      deletable: !soloLectura,
      data: { grupo: g, entradas, salidas: salidasMacro, soloLectura },
    });
  }
  for (const n of notas(grafo)) {
    nodos.push({
      id: `${PREFIJO_NOTA}${n.id}`,
      type: "nota",
      position: { x: n.posicion[0], y: n.posicion[1] },
      draggable: !soloLectura,
      deletable: !soloLectura,
      data: { nota: n, soloLectura },
    });
  }
  return { nodos: [...marcos, ...nodos], cables };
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
