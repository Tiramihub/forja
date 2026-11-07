/** Lógica de la pantalla de paridad: los criterios de §11 y ADR-0031 sobre `paridad.json`. Los
 * umbrales son los de `core/mql/paridad.py`; la API no los sirve, así que aquí van con una
 * prueba que los fija. */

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
  const netoPorPct = r.dif_neto_pct !== null && r.dif_neto_pct < UMBRALES.neto;
  const netoPorMovido = r.dif_movido_pct !== null && r.dif_movido_pct <= UMBRALES.movido;
  return [
    {
      clave: "coincidencia",
      nombre: "Operaciones que coinciden",
      detalle: `al menos el ${UMBRALES.coincidencia} % en dirección y entrada, con ±1 barra`,
      pasa: r.pct_coincidencia >= UMBRALES.coincidencia,
    },
    {
      clave: "neto",
      nombre: "Beneficio neto",
      detalle: `diferencia menor del ${UMBRALES.neto} % del neto o hasta el ${UMBRALES.movido} % del dinero movido`,
      pasa: netoPorPct || netoPorMovido,
    },
  ];
}

/** ns UTC → "AAAA-MM-DD HH:MM". */
export function fechaNs(ns: number): string {
  return new Date(Math.floor(ns / 1e6)).toISOString().slice(0, 16).replace("T", " ");
}
