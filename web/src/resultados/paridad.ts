/** Lógica de la pantalla de paridad: los criterios de §11 y ADR-0031 sobre `paridad.json`. Desde
 * el cierre de la fase 4 el núcleo escribe cada criterio y sus umbrales en el resultado, y la
 * pantalla los lee. Los de aquí solo sirven para los resultados anteriores, que no los traen. */

export const UMBRALES = { coincidencia: 95, neto: 5, movido: 1 } as const;

export interface ResultadoParidad {
  n_motor: number;
  n_mt5: number;
  coincidentes: number;
  pct_coincidencia: number;
  neto_motor: number;
  neto_mt5: number;
  dif_neto_pct: number | null;
  pasa: boolean;
  dinero_movido: number;
  dif_movido_pct: number | null;
  primera_divergencia: string | null;
  solo_motor: number[];
  solo_mt5: number[];
  coincidencia_ok?: boolean;
  neto_ok?: boolean;
  umbrales?: { coincidencia: number; neto: number; movido: number };
}

export interface DatosParidad {
  estrategia: string;
  simbolo: string;
  dataset_id: string;
  desde: string;
  hasta: string;
  modelo: string;
  resultado: ResultadoParidad;
  avisos: string[];
}

export interface Criterio {
  clave: string;
  nombre: string;
  detalle: string;
  pasa: boolean;
}

/** Los dos criterios: coincidencia de operaciones y beneficio neto. El neto pasa por el % del neto
 * o, si no, por el % del dinero movido (ADR-0031). */
export function criteriosParidad(r: ResultadoParidad): Criterio[] {
  const u = r.umbrales ?? UMBRALES;
  const netoPorPct = r.dif_neto_pct !== null && r.dif_neto_pct < u.neto;
  const netoPorMovido = r.dif_movido_pct !== null && r.dif_movido_pct <= u.movido;
  return [
    {
      clave: "coincidencia",
      nombre: "Operaciones que coinciden",
      detalle: `al menos el ${u.coincidencia} % en dirección y entrada, con ±1 barra`,
      pasa: r.coincidencia_ok ?? r.pct_coincidencia >= u.coincidencia,
    },
    {
      clave: "neto",
      nombre: "Beneficio neto",
      detalle: `diferencia menor del ${u.neto} % del neto o hasta el ${u.movido} % del dinero movido`,
      pasa: r.neto_ok ?? (netoPorPct || netoPorMovido),
    },
  ];
}

/** ns UTC → "AAAA-MM-DD HH:MM". */
export function fechaNs(ns: number): string {
  return new Date(Math.floor(ns / 1e6)).toISOString().slice(0, 16).replace("T", " ");
}
