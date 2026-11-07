/** El grafo 1.1 y el catálogo tal como los sirve la API (`core/graph/esquema.py`, `catalogo.py`).
 *
 * El lienzo edita este grafo y nada más (§6): es la única fuente de verdad. Lo que React Flow
 * dibuja se deriva de él en cada cambio (`flujo.ts`).
 */
import type { TipoPuerto } from "../diseno";

export type Timeframe = "M1" | "M5" | "M15" | "M30" | "H1" | "H4" | "D1";
export const TIMEFRAMES: Timeframe[] = ["M1", "M5", "M15", "M30", "H1", "H4", "D1"];

export interface ParamNumerico {
  valor: number;
  min?: number | null;
  max?: number | null;
  paso?: number | null;
  optimizable?: boolean;
}

export interface ParamOpcion {
  valor: string;
  optimizable?: boolean;
  candidatos?: string[] | null;
}

export type Param = ParamNumerico | ParamOpcion;

export interface NodoGrafo {
  id: string;
  tipo: string;
  entradas?: Record<string, string>;
  params?: Record<string, Param>;
  nota?: string | null;
  posicion?: [number, number] | null;
}

/** Un macro-nodo del lienzo (ADR-0039): solo vista, el grafo sigue plano. */
export interface Grupo {
  id: string;
  nombre: string;
  nodos: string[];
  plegado?: boolean;
  posicion?: [number, number] | null;
}

export interface NotaLienzo {
  id: string;
  texto: string;
  posicion: [number, number];
}

export interface Lienzo {
  grupos?: Grupo[];
  notas?: NotaLienzo[];
}

export interface Grafo {
  schema_version: string;
  id: string;
  nombre: string;
  simbolo_por_defecto?: string | null;
  timeframe: Timeframe;
  nodos: NodoGrafo[];
  excepcion_sin_stop?: string | null;
  propietario?: string | null;
  lienzo?: Lienzo | null;
}

export interface EspecParam {
  tipo: "int" | "float" | "opcion";
  min?: number | null;
  max?: number | null;
  opciones?: string[] | null;
  por_defecto?: number | string | null;
  descripcion?: string;
}

export interface TipoNodo {
  tipo: string;
  categoria: string;
  entradas: Record<string, TipoPuerto>;
  entradas_opcionales: Record<string, TipoPuerto>;
  salidas: Record<string, TipoPuerto>;
  params: Record<string, EspecParam>;
  repinta: boolean;
  variante_confirmada: string | null;
  es_stop: boolean;
  requiere_stop: boolean;
  exportable: boolean;
  descripcion: string;
}

export interface ErrorGrafo {
  codigo: string;
  nodo: string | null;
  mensaje: string;
}

/** Qué entradas admite cada tipo de salida (G05), servido por la API desde `core/graph/tipos.py`. */
export type Compatibles = Record<TipoPuerto, TipoPuerto[]>;

export function esNumerico(p: Param): p is ParamNumerico {
  return typeof p.valor === "number";
}

export const VERSION_ESQUEMA = "1.1";

export function grafoVacio(id: string, nombre: string): Grafo {
  return { schema_version: VERSION_ESQUEMA, id, nombre, timeframe: "H1", nodos: [] };
}

/** Un id de grafo válido (`^[a-z0-9][a-z0-9_-]{0,63}$`) a partir de un nombre. */
export function idDeNombre(nombre: string): string {
  const id = nombre
    .toLowerCase()
    .normalize("NFD")
    .replace(/[̀-ͯ]/g, "")
    .replace(/[^a-z0-9_-]+/g, "-")
    .replace(/^[^a-z0-9]+/, "")
    .replace(/-+$/, "")
    .slice(0, 64);
  return id || "estrategia";
}

/** Texto canónico del grafo: claves ordenadas y sin nulos. Dos grafos con el mismo texto se
 * guardan igual, así que sirve para saber si hay cambios sin guardar. */
export function canonico(valor: unknown): string {
  const limpiar = (v: unknown): unknown => {
    if (Array.isArray(v)) return v.map(limpiar);
    if (v && typeof v === "object") {
      return Object.fromEntries(
        Object.entries(v as Record<string, unknown>)
          .filter(([, x]) => x !== null && x !== undefined)
          .sort(([a], [b]) => (a < b ? -1 : a > b ? 1 : 0))
          .map(([k, x]) => [k, limpiar(x)]),
      );
    }
    return v;
  };
  return JSON.stringify(limpiar(valor));
}

/** El texto canónico de la lógica: sin posiciones ni notas, que no cambian lo que calcula el
 * grafo. Sirve de clave para no volver a pedir la vista previa al mover un nodo. */
export function canonicoLogica(g: Grafo): string {
  return canonico({
    ...g,
    nodos: g.nodos.map((n) => ({ ...n, posicion: null, nota: null })),
    lienzo: null,
  });
}
