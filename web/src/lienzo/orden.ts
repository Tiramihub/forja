/** Lo que enseña la tarjeta de orden: cada valor y si llega por cable o es del nodo (§6). */
import type { CampoOrden, ChipOrden } from "../diseno";
import { nombreCorto, type Catalogo } from "./catalogo";
import { resolver } from "./edicion";
import type { ErrorGrafo, Grafo, NodoGrafo, TipoNodo } from "./modelo";

export interface DatosOrden {
  titulo: string;
  estado: string;
  campos: CampoOrden[];
  chips: ChipOrden[];
}

/** El valor de un parámetro: el del nodo o, si no lo lleva, el del catálogo. */
export function valorParam(n: NodoGrafo, tn: TipoNodo | undefined, nombre: string): string {
  const v = n.params?.[nombre]?.valor ?? tn?.params[nombre]?.por_defecto;
  return v === undefined || v === null ? "—" : String(v);
}

function resumen(n: NodoGrafo, tn: TipoNodo | undefined): string {
  return Object.keys(tn?.params ?? n.params ?? {})
    .filter((k) => k !== "magico")
    .map((k) => `${k} ${valorParam(n, tn, k)}`)
    .join(" · ");
}

/** Los nodos que cuelgan de la orden por su entrada `orden`. */
export function colgados(grafo: Grafo, cat: Catalogo, orden: string): NodoGrafo[] {
  return grafo.nodos.filter((n) => {
    const ref = n.entradas?.orden;
    return ref !== undefined && resolver(ref, grafo, cat)?.nodo === orden;
  });
}

function campoDeNodos(
  etiqueta: string,
  nodos: NodoGrafo[],
  cat: Catalogo,
  vacio: string,
  valor: (n: NodoGrafo, tn: TipoNodo | undefined) => string = (n) => nombreCorto(n.tipo),
): CampoOrden {
  if (!nodos.length) return { etiqueta, valor: "—", origen: "vacio", detalle: vacio };
  return {
    etiqueta,
    valor: nodos.map((n) => valor(n, cat.buscar(n.tipo))).join(" + "),
    origen: "cable",
    detalle: nodos.map((n) => `${n.id}: ${resumen(n, cat.buscar(n.tipo))}`).join("; "),
  };
}

function textoRiesgo(n: NodoGrafo, tn: TipoNodo | undefined): string {
  if (n.tipo === "riesgo.porcentaje") return `${valorParam(n, tn, "riesgo_pct")} % del capital`;
  if (n.tipo === "riesgo.dinero") return `${valorParam(n, tn, "importe")} por operación`;
  if (n.tipo === "riesgo.lote_fijo") return `${valorParam(n, tn, "lotes")} lotes`;
  return nombreCorto(n.tipo);
}

const PARAMS_COMO_CHIP = ["colocacion", "cancelar", "expiracion_barras", "oco_ambiguo"];

export function datosOrden(
  grafo: Grafo,
  cat: Catalogo,
  ordenId: string,
  errores: ErrorGrafo[] = [],
): DatosOrden | null {
  const orden = grafo.nodos.find((n) => n.id === ordenId);
  const tn = orden && cat.buscar(orden.tipo);
  if (!orden || !tn || tn.categoria !== "orden") return null;
  const hijos = colgados(grafo, cat, ordenId);
  const tipoDe = (n: NodoGrafo) => cat.buscar(n.tipo);
  const stops = hijos.filter((n) => tipoDe(n)?.es_stop);
  const objetivos = hijos.filter((n) => n.tipo.startsWith("salida.objetivo_"));
  const riesgos = hijos.filter((n) => tipoDe(n)?.categoria === "riesgo");
  const otras = hijos.filter(
    (n) => tipoDe(n)?.categoria === "salida" && !stops.includes(n) && !objetivos.includes(n),
  );
  const sinStop = grafo.excepcion_sin_stop
    ? `Sin stop por excepción: ${grafo.excepcion_sin_stop}`
    : "La orden necesita un stop (G09)";

  const campos: CampoOrden[] = [
    {
      etiqueta: "Dirección",
      valor: valorParam(orden, tn, "direccion"),
      origen: "nodo",
    },
    campoDeNodos("Stop", stops, cat, sinStop),
    campoDeNodos("Objetivo", objetivos, cat, "Sin objetivo: sale por el stop o por otras salidas"),
    campoDeNodos("Lote", riesgos, cat, "Falta un nodo de riesgo (G08)", textoRiesgo),
    "max_posiciones" in tn.params
      ? {
          etiqueta: "Máx. posiciones",
          valor: valorParam(orden, tn, "max_posiciones"),
          origen: "nodo",
        }
      : {
          etiqueta: "Máx. posiciones",
          valor: "1",
          origen: "auto",
          detalle: "Este tipo de orden abre una posición cada vez",
        },
    {
      etiqueta: "Número mágico",
      valor: "Del hash de lógica",
      origen: "auto",
      detalle: "Lo fija el exportador MQL al generar el EA",
    },
    {
      etiqueta: "Spread máximo",
      valor: "—",
      origen: "vacio",
      detalle: "El grafo todavía no lo fija",
    },
    { etiqueta: "Margen", valor: "—", origen: "vacio", detalle: "El grafo todavía no lo fija" },
  ];
  const chips: ChipOrden[] = [
    ...otras.map((n) => ({ texto: nombreCorto(n.tipo), origen: "cable" as const })),
    ...PARAMS_COMO_CHIP.filter((k) => k in tn.params).map((k) => ({
      texto: `${k}: ${valorParam(orden, tn, k)}`,
      origen: "nodo" as const,
    })),
  ];
  const ids = new Set([ordenId, ...hijos.map((n) => n.id)]);
  const malos = errores.filter((e) => e.nodo !== null && ids.has(e.nodo)).length;
  return {
    titulo: `${ordenId} · ${nombreCorto(orden.tipo)}`,
    estado: malos ? `${malos} ${malos === 1 ? "error" : "errores"}` : "Lista",
    campos,
    chips,
  };
}
