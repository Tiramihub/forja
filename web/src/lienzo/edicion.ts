/** Operaciones de edición sobre el grafo. Todas son puras: devuelven un grafo nuevo.
 *
 * Las comprobaciones de aquí (tipos, ciclos, ids) solo evitan gestos que el núcleo rechazaría.
 * Quien decide es la validación G01-G12 de la API, que corre en cada cambio.
 */
import type { TipoPuerto } from "../diseno";
import type { Catalogo } from "./catalogo";
import { nombreCorto } from "./catalogo";
import type { Grafo, Grupo, Lienzo, NodoGrafo, NotaLienzo, Param, TipoNodo } from "./modelo";

/** El patrón de id de nodo de `core/graph/validar.py` (G01). */
export const PATRON_ID = /^[a-z][a-z0-9_]{0,40}$/;

export function partir(ref: string): [string, string | null] | null {
  const [nodo, puerto, ...resto] = ref.split(".");
  if (nodo === undefined || resto.length) return null;
  return [nodo, puerto ?? null];
}

export interface Origen {
  nodo: string;
  puerto: string;
  tipo: TipoPuerto;
  fuente: boolean;
}

/** A qué salida apunta una referencia: `nodo` (su salida por defecto), `nodo.puerto` o una
 * fuente de sistema (`precio.close`). */
export function resolver(ref: string, grafo: Grafo, cat: Catalogo): Origen | null {
  const partes = partir(ref);
  if (!partes) return null;
  const [nodo, puerto] = partes;
  const n = grafo.nodos.find((x) => x.id === nodo);
  const tn = n ? cat.buscar(n.tipo) : cat.fuente(nodo);
  if (!tn) return null;
  const p = puerto ?? Object.keys(tn.salidas)[0];
  const tipo = p === undefined ? undefined : tn.salidas[p];
  if (p === undefined || tipo === undefined) return null;
  return { nodo, puerto: p, tipo, fuente: !n };
}

function conNodos(grafo: Grafo, nodos: NodoGrafo[]): Grafo {
  return { ...grafo, nodos };
}

function cambiarNodo(grafo: Grafo, id: string, f: (n: NodoGrafo) => NodoGrafo): Grafo {
  return conNodos(
    grafo,
    grafo.nodos.map((n) => (n.id === id ? f(n) : n)),
  );
}

function limpiarId(base: string): string {
  const id = base
    .toLowerCase()
    .normalize("NFD")
    .replace(/[̀-ͯ]/g, "")
    .replace(/[^a-z0-9_]+/g, "_")
    .replace(/^[^a-z]+/, "")
    .slice(0, 34);
  return id || "nodo";
}

/** Un id libre a partir de `base`: ni repetido ni el nombre de una fuente de sistema. */
export function nuevoId(
  grafo: Grafo,
  base: string,
  cat: Catalogo,
  ocupados: Iterable<string> = [],
): string {
  const raiz = limpiarId(base);
  const usados = new Set([...grafo.nodos.map((n) => n.id), ...cat.nombresDeFuente(), ...ocupados]);
  if (!usados.has(raiz)) return raiz;
  for (let i = 2; ; i++) {
    const c = `${raiz}_${i}`;
    if (!usados.has(c)) return c;
  }
}

/** Los parámetros del catálogo con su valor por defecto. Si el catálogo no da ninguno, el
 * mínimo o la primera opción, para que se vean y se puedan editar. */
export function paramsPorDefecto(tn: TipoNodo): Record<string, Param> {
  const params: Record<string, Param> = {};
  for (const [nombre, e] of Object.entries(tn.params)) {
    if (e.tipo === "opcion") {
      const valor = typeof e.por_defecto === "string" ? e.por_defecto : (e.opciones?.[0] ?? "");
      params[nombre] = { valor };
    } else {
      const valor = typeof e.por_defecto === "number" ? e.por_defecto : (e.min ?? 0);
      params[nombre] = { valor };
    }
  }
  return params;
}

export function redondearPosicion(x: number, y: number): [number, number] {
  return [Math.round(x), Math.round(y)];
}

export function anadirNodo(
  grafo: Grafo,
  tn: TipoNodo,
  cat: Catalogo,
  posicion: [number, number],
): { grafo: Grafo; id: string } {
  const id = nuevoId(grafo, nombreCorto(tn.tipo), cat);
  const nodo: NodoGrafo = {
    id,
    tipo: tn.tipo,
    entradas: {},
    params: paramsPorDefecto(tn),
    posicion: redondearPosicion(...posicion),
  };
  return { grafo: conNodos(grafo, [...grafo.nodos, nodo]), id };
}

function sinReferenciasA(n: NodoGrafo, ids: Set<string>): NodoGrafo {
  const entradas = Object.fromEntries(
    Object.entries(n.entradas ?? {}).filter(([, ref]) => !ids.has(partir(ref)?.[0] ?? "")),
  );
  return { ...n, entradas };
}

/** Borra los nodos y los cables que salen de ellos. Las entradas que se quedan sin cable las
 * marcará G04 en rojo, que es lo que debe pasar. */
export function borrarNodos(grafo: Grafo, ids: Iterable<string>): Grafo {
  const fuera = new Set(ids);
  const g = conNodos(
    grafo,
    grafo.nodos.filter((n) => !fuera.has(n.id)).map((n) => sinReferenciasA(n, fuera)),
  );
  // Un grupo pierde los nodos borrados; si se queda vacío, desaparece (ADR-0039).
  return conGrupos(
    g,
    grupos(g)
      .map((x) => ({ ...x, nodos: x.nodos.filter((n) => !fuera.has(n)) }))
      .filter((x) => x.nodos.length > 0),
  );
}

export function conectar(
  grafo: Grafo,
  destino: string,
  entrada: string,
  origen: string,
  puerto: string,
): Grafo {
  return cambiarNodo(grafo, destino, (n) => ({
    ...n,
    entradas: { ...n.entradas, [entrada]: `${origen}.${puerto}` },
  }));
}

export function desconectar(grafo: Grafo, destino: string, entrada: string): Grafo {
  return cambiarNodo(grafo, destino, (n) => {
    const entradas = { ...n.entradas };
    delete entradas[entrada];
    return { ...n, entradas };
  });
}

/** `undefined` quita el parámetro: vale entonces el del catálogo. */
export function fijarParam(
  grafo: Grafo,
  id: string,
  nombre: string,
  param: Param | undefined,
): Grafo {
  return cambiarNodo(grafo, id, (n) => {
    const params = { ...n.params };
    if (param === undefined) delete params[nombre];
    else params[nombre] = param;
    return { ...n, params };
  });
}

export function fijarNota(grafo: Grafo, id: string, nota: string): Grafo {
  return cambiarNodo(grafo, id, (n) => {
    const otro = { ...n };
    delete otro.nota;
    return nota.trim() ? { ...otro, nota } : otro;
  });
}

export function mover(grafo: Grafo, posiciones: Map<string, [number, number]>): Grafo {
  if (posiciones.size === 0) return grafo;
  return conNodos(
    grafo,
    grafo.nodos.map((n) => {
      const p = posiciones.get(n.id);
      return p ? { ...n, posicion: redondearPosicion(...p) } : n;
    }),
  );
}

export class ErrorEdicion extends Error {}

/** Cambia el id de un nodo y todas las referencias a él. */
export function renombrar(grafo: Grafo, viejo: string, nuevo: string, cat: Catalogo): Grafo {
  if (viejo === nuevo) return grafo;
  if (!PATRON_ID.test(nuevo)) {
    throw new ErrorEdicion(
      "el id empieza por una letra y lleva solo minúsculas, cifras y _ (hasta 41)",
    );
  }
  if (cat.nombresDeFuente().includes(nuevo))
    throw new ErrorEdicion(`${nuevo} es una fuente de sistema`);
  if (grafo.nodos.some((n) => n.id === nuevo)) throw new ErrorEdicion(`${nuevo} ya existe`);
  const rehacer = (ref: string): string => {
    const p = partir(ref);
    if (!p || p[0] !== viejo) return ref;
    return p[1] === null ? nuevo : `${nuevo}.${p[1]}`;
  };
  const g = conNodos(
    grafo,
    grafo.nodos.map((n) => ({
      ...n,
      id: n.id === viejo ? nuevo : n.id,
      entradas: Object.fromEntries(
        Object.entries(n.entradas ?? {}).map(([k, ref]) => [k, rehacer(ref)]),
      ),
    })),
  );
  return conGrupos(
    g,
    grupos(g).map((x) => ({ ...x, nodos: x.nodos.map((n) => (n === viejo ? nuevo : n)) })),
  );
}

export function copiar(grafo: Grafo, ids: Iterable<string>): NodoGrafo[] {
  const dentro = new Set(ids);
  return structuredClone(grafo.nodos.filter((n) => dentro.has(n.id)));
}

/** Pega nodos copiados con ids nuevos. Los cables entre ellos se conservan; los que venían de
 * fuera, solo si su origen sigue en el grafo. */
export function pegar(
  grafo: Grafo,
  nodos: NodoGrafo[],
  cat: Catalogo,
  desplazamiento: [number, number] = [40, 40],
): { grafo: Grafo; ids: string[] } {
  const mapa = new Map<string, string>();
  for (const n of nodos) {
    mapa.set(n.id, nuevoId(grafo, n.id.replace(/_\d+$/, ""), cat, mapa.values()));
  }
  const existe = (id: string) =>
    grafo.nodos.some((n) => n.id === id) || cat.fuente(id) !== undefined;
  const nuevos = nodos.map((n): NodoGrafo => {
    const entradas: Record<string, string> = {};
    for (const [k, ref] of Object.entries(n.entradas ?? {})) {
      const p = partir(ref);
      if (!p) continue;
      const otro = mapa.get(p[0]);
      if (otro) entradas[k] = p[1] === null ? otro : `${otro}.${p[1]}`;
      else if (existe(p[0])) entradas[k] = ref;
    }
    const [x, y] = n.posicion ?? [0, 0];
    return {
      ...structuredClone(n),
      id: mapa.get(n.id) ?? n.id,
      entradas,
      posicion: redondearPosicion(x + desplazamiento[0], y + desplazamiento[1]),
    };
  });
  return { grafo: conNodos(grafo, [...grafo.nodos, ...nuevos]), ids: nuevos.map((n) => n.id) };
}

/** Los nodos de los que depende `id`, directa o indirectamente (sin contarlo a él). */
function dependencias(grafo: Grafo, id: string): Set<string> {
  const porId = new Map(grafo.nodos.map((n) => [n.id, n]));
  const vistos = new Set<string>();
  const pila = [id];
  while (pila.length) {
    const n = porId.get(pila.pop() ?? "");
    for (const ref of Object.values(n?.entradas ?? {})) {
      const o = partir(ref)?.[0];
      if (o && porId.has(o) && !vistos.has(o)) {
        vistos.add(o);
        pila.push(o);
      }
    }
  }
  return vistos;
}

export interface Conexion {
  origen: string;
  puerto: string;
  destino: string;
  entrada: string;
}

export type Veredicto = { ok: true } | { ok: false; motivo: string };

/** Si se puede soltar este cable: los tipos de los dos puertos y que no cierre un ciclo. */
export function puedeConectar(grafo: Grafo, cat: Catalogo, c: Conexion): Veredicto {
  if (c.origen === c.destino) return { ok: false, motivo: "un nodo no se conecta consigo mismo" };
  const destino = grafo.nodos.find((n) => n.id === c.destino);
  const tnDestino = destino && cat.buscar(destino.tipo);
  const entrada = tnDestino && cat.entradas(tnDestino).find((e) => e.nombre === c.entrada);
  if (!entrada) return { ok: false, motivo: `${c.destino} no tiene la entrada ${c.entrada}` };
  const origen = resolver(`${c.origen}.${c.puerto}`, grafo, cat);
  if (!origen) return { ok: false, motivo: `${c.origen} no tiene la salida ${c.puerto}` };
  if (!cat.compatible(origen.tipo, entrada.tipo)) {
    return {
      ok: false,
      motivo: `una salida de tipo ${origen.tipo} no entra en una entrada de tipo ${entrada.tipo}`,
    };
  }
  if (!origen.fuente && dependencias(grafo, c.origen).has(c.destino)) {
    return { ok: false, motivo: "ese cable cerraría un ciclo" };
  }
  return { ok: true };
}

/** Las fuentes de sistema que usa el grafo. */
export function fuentesUsadas(grafo: Grafo, cat: Catalogo): string[] {
  const ids = new Set(grafo.nodos.map((n) => n.id));
  const fuentes = new Set<string>();
  for (const n of grafo.nodos) {
    for (const ref of Object.values(n.entradas ?? {})) {
      const o = partir(ref)?.[0];
      if (o && !ids.has(o) && cat.fuente(o)) fuentes.add(o);
    }
  }
  return [...fuentes].sort();
}

// --- lienzo: grupos (macro-nodos) y notas sueltas (ADR-0039) -------------------------------
//
// Solo vista: el grafo sigue plano. Ni el motor ni el generador los leen, y no cambian el hash de
// lógica. Sin grupos ni notas, el grafo no lleva `lienzo` (y su hash completo es el de siempre).

export function grupos(grafo: Grafo): Grupo[] {
  return grafo.lienzo?.grupos ?? [];
}

export function notas(grafo: Grafo): NotaLienzo[] {
  return grafo.lienzo?.notas ?? [];
}

function conLienzo(grafo: Grafo, lienzo: Lienzo): Grafo {
  const g = { ...grafo };
  const limpio: Lienzo = {};
  if (lienzo.grupos?.length) limpio.grupos = lienzo.grupos;
  if (lienzo.notas?.length) limpio.notas = lienzo.notas;
  if (limpio.grupos || limpio.notas) g.lienzo = limpio;
  else delete g.lienzo;
  return g;
}

function conGrupos(grafo: Grafo, lista: Grupo[]): Grafo {
  return conLienzo(grafo, { grupos: lista, notas: notas(grafo) });
}

function conNotas(grafo: Grafo, lista: NotaLienzo[]): Grafo {
  return conLienzo(grafo, { grupos: grupos(grafo), notas: lista });
}

function idLibre(base: string, usados: Set<string>): string {
  let id = base;
  for (let k = 2; usados.has(id); k++) id = `${base}_${k}`;
  return id;
}

export function grupoDe(grafo: Grafo, nodo: string): Grupo | undefined {
  return grupos(grafo).find((x) => x.nodos.includes(nodo));
}

/** Agrupa los nodos en un macro-nodo. Los que ya estaban en otro grupo salen de él. */
export function agrupar(
  grafo: Grafo,
  ids: string[],
  nombre = "Grupo",
): { grafo: Grafo; id: string } {
  const existen = new Set(grafo.nodos.map((n) => n.id));
  const dentro = ids.filter((i) => existen.has(i));
  if (dentro.length < 2) throw new ErrorEdicion("elige al menos dos nodos para agruparlos");
  const resto = grupos(grafo)
    .map((x) => ({ ...x, nodos: x.nodos.filter((n) => !dentro.includes(n)) }))
    .filter((x) => x.nodos.length > 0);
  const id = idLibre("grupo", new Set(grupos(grafo).map((x) => x.id)));
  return { grafo: conGrupos(grafo, [...resto, { id, nombre, nodos: dentro }]), id };
}

export function desagrupar(grafo: Grafo, id: string): Grafo {
  return conGrupos(
    grafo,
    grupos(grafo).filter((x) => x.id !== id),
  );
}

export function cambiarGrupo(
  grafo: Grafo,
  id: string,
  cambios: Partial<Omit<Grupo, "id" | "nodos">>,
): Grafo {
  return conGrupos(
    grafo,
    grupos(grafo).map((x) => (x.id === id ? { ...x, ...cambios } : x)),
  );
}

/** Pliega o despliega. Al plegar, el macro-nodo se pone donde estaban sus nodos (arriba a la
 * izquierda), si no tenía sitio propio. */
export function plegar(grafo: Grafo, id: string, plegado: boolean): Grafo {
  const g = grupos(grafo).find((x) => x.id === id);
  if (!g) return grafo;
  let posicion = g.posicion ?? null;
  if (plegado && !posicion) {
    const pos = grafo.nodos
      .filter((n) => g.nodos.includes(n.id) && n.posicion)
      .map((n) => n.posicion as [number, number]);
    if (pos.length)
      posicion = [Math.min(...pos.map((p) => p[0])), Math.min(...pos.map((p) => p[1]))];
  }
  return cambiarGrupo(grafo, id, { plegado, posicion });
}

export function anadirNota(
  grafo: Grafo,
  posicion: [number, number],
  texto = "",
): { grafo: Grafo; id: string } {
  const id = idLibre("nota", new Set(notas(grafo).map((x) => x.id)));
  return {
    grafo: conNotas(grafo, [
      ...notas(grafo),
      { id, texto, posicion: redondearPosicion(...posicion) },
    ]),
    id,
  };
}

export function cambiarNota(
  grafo: Grafo,
  id: string,
  cambios: Partial<Omit<NotaLienzo, "id">>,
): Grafo {
  return conNotas(
    grafo,
    notas(grafo).map((x) =>
      x.id === id
        ? {
            ...x,
            ...cambios,
            ...(cambios.posicion ? { posicion: redondearPosicion(...cambios.posicion) } : {}),
          }
        : x,
    ),
  );
}

export function borrarNota(grafo: Grafo, id: string): Grafo {
  return conNotas(
    grafo,
    notas(grafo).filter((x) => x.id !== id),
  );
}
