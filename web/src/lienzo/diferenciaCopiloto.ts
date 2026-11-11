/** El Copilot en el lienzo (plan de la fase 6, §4): la propuesta se ve como diferencia sobre el
 * grafo actual y se acepta por partes. Aplicar las operaciones lo hace la API (la misma lógica
 * que validó la propuesta); aquí solo se dibuja la diferencia y se colocan los nodos nuevos. */
import type { OperacionCopiloto } from "./api";
import { partir } from "./edicion";
import type { Marca } from "./flujo";
import { canonico, type Grafo, type NodoGrafo } from "./modelo";

export interface DiferenciaCopiloto {
  marcas: Record<string, Marca>;
  borrados: string[];
}

function logica(n: NodoGrafo): string {
  return canonico({ ...n, posicion: null, nota: null });
}

/** Qué nodos añade, cambia o borra la propuesta frente al grafo actual. */
export function diferenciaCopiloto(actual: Grafo, propuesto: Grafo): DiferenciaCopiloto {
  const antes = new Map(actual.nodos.map((n) => [n.id, n]));
  const marcas: Record<string, Marca> = {};
  for (const n of propuesto.nodos) {
    const viejo = antes.get(n.id);
    if (!viejo) marcas[n.id] = "anadido";
    else if (logica(viejo) !== logica(n)) marcas[n.id] = "cambiado";
  }
  const ahora = new Set(propuesto.nodos.map((n) => n.id));
  return { marcas, borrados: actual.nodos.filter((n) => !ahora.has(n.id)).map((n) => n.id) };
}

const PASO_X = 230;
const PASO_Y = 130;

/** Los nodos nuevos, sin posición, se colocan por capas (cada uno a la derecha de lo que lo
 * alimenta), a la derecha de lo que ya había. Los que ya estaban no se mueven. */
export function colocarNuevos(propuesto: Grafo): Grafo {
  const sin = propuesto.nodos.filter((n) => !n.posicion);
  if (!sin.length) return propuesto;
  const con = propuesto.nodos.filter((n) => n.posicion);
  const x0 = con.length ? Math.max(...con.map((n) => n.posicion![0])) + PASO_X + 40 : 0;
  const y0 = con.length ? Math.min(...con.map((n) => n.posicion![1])) : 0;
  const porId = new Map(propuesto.nodos.map((n) => [n.id, n]));
  const capa = new Map<string, number>();
  const capaDe = (id: string, visitados: Set<string>): number => {
    const ya = capa.get(id);
    if (ya !== undefined) return ya;
    const n = porId.get(id);
    if (!n || n.posicion || visitados.has(id)) return -1; // fuera, ya colocado, o un ciclo
    visitados.add(id);
    let c = 0;
    for (const ref of Object.values(n.entradas ?? {})) {
      const origen = partir(ref)?.[0];
      if (origen) c = Math.max(c, capaDe(origen, visitados) + 1);
    }
    capa.set(id, c);
    return c;
  };
  for (const n of sin) capaDe(n.id, new Set());
  const filas = new Map<number, number>();
  const colocados = new Map<string, [number, number]>();
  for (const n of sin) {
    const c = capa.get(n.id) ?? 0;
    const fila = filas.get(c) ?? 0;
    filas.set(c, fila + 1);
    colocados.set(n.id, [x0 + c * PASO_X, y0 + fila * PASO_Y]);
  }
  return {
    ...propuesto,
    nodos: propuesto.nodos.map((n) =>
      colocados.has(n.id) ? { ...n, posicion: colocados.get(n.id)! } : n,
    ),
  };
}

/** Una línea legible de cada operación, para la lista que se acepta por partes. */
export function describir(op: OperacionCopiloto): string {
  switch (op.op) {
    case "agregar_nodo": {
      const p = op.params.map((x) => `${x.param}=${x.valor}`).join(", ");
      return `Añade ${op.nodo} (${op.tipo}${p ? `, ${p}` : ""})`;
    }
    case "conectar":
      return `Conecta ${op.origen} → ${op.nodo}.${op.entrada}`;
    case "cambiar_parametro":
      return `${op.nodo}: ${op.param} = ${op.valor}`;
    case "eliminar":
      return `Borra ${op.nodo}`;
    case "cambiar_grafo":
      return `El grafo: ${op.param} = ${op.valor}`;
  }
}
