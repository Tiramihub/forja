/** Lo que leen las pantallas de validación, examen y lote: forma de `informe.json`,
 * `examen.json` y `lote.json` (núcleo: `core/flujos/validar.py` y `core/flujos/lote.py`). */
import { useQuery } from "@tanstack/react-query";
import type { Veredicto } from "../diseno";

export type EstadoCapa = "aprobado" | "advertencia" | "falla" | "no_aplica" | "no_evaluada";

export const ETIQUETA_ESTADO: Record<EstadoCapa, string> = {
  aprobado: "Aprobada",
  advertencia: "Advertencia",
  falla: "Falla",
  no_aplica: "No aplica",
  no_evaluada: "No evaluada",
};

export interface Capa {
  clave: string;
  nombre: string;
  estado: EstadoCapa;
  explicacion: string;
  motivo?: string | null;
}

export interface Tramo {
  desde: number;
  hasta: number;
  operaciones: number;
  neto: number;
  pf: number | null;
  sharpe: number | null;
  retorno_anual_pct: number;
  max_dd_pct: number;
  neto_sin_mejor_anio: number;
  neto_sin_mejores_5pct: number;
}

export interface Informe {
  veredicto: Veredicto;
  preveredicto?: Veredicto;
  motivos: string[];
  explicacion: string;
  aviso: string;
  simbolo: string;
  tf: string;
  capas: Capa[];
  tramos: { entrenamiento: Tramo; prueba: Tramo; total: Tramo };
  pruebas_familia: number;
  semilla: number;
  corte_holdout: string;
  embudo: Capa[];
  dsr: {
    dsr: number;
    pasa: boolean;
    n_pruebas: number;
    n_efectiva: number;
    sr_umbral: number;
  } | null;
  azar: {
    p: number;
    percentil: number;
    pasa: boolean;
    n_efectiva: number;
    simulaciones: number;
  } | null;
  pbo: {
    aplica: boolean;
    pasa: boolean;
    pbo: number | null;
    variantes: number;
  } | null;
  walkforward: Record<
    string,
    {
      wfe: number | null;
      pct_rentables: number | null;
      reducidas: boolean;
      ventanas: {
        k: number;
        prueba_desde: string;
        prueba_hasta: string;
        sharpe_dentro: number | null;
        sharpe_fuera: number | null;
        neto_fuera: number;
      }[];
    }
  >;
  sensibilidad: {
    clase: string;
    pct: number;
    variantes: {
      nivel: number;
      param: string;
      pasa: boolean;
      primer_fallo: string | null;
      sharpe_fuera: number | null;
    }[];
  } | null;
  montecarlo: {
    dd_historico_pct: number;
    dd_p95_pct: number;
    ruina_pct: number;
    aprueba_dd: boolean;
    aprueba_ruina: boolean;
    prob_perdida_pct: number;
  } | null;
  cementerio?: unknown;
}

export interface Examen {
  apertura_id: number;
  aperturas_del_activo: number;
  gastado: boolean;
  holdout: Tramo;
  criterios: Capa[];
  pasa: boolean;
  veredicto: Veredicto;
  motivos: string[];
  explicacion: string;
}

export interface Pareja {
  estrategia: string;
  simbolo: string;
  veredicto: Veredicto | null;
  motivos: string[];
  carpeta: string | null;
  error?: string | null;
}

export interface Lote {
  tf: string;
  simbolos: string[];
  estrategias: string[];
  parejas: Pareja[];
}

export interface AperturaHoldout {
  creada: string;
  timeframe: string;
  hash_logica: string;
  veredicto: string | null;
}

export interface EstadoExamen {
  simbolo: string;
  aperturas: number;
  lista: AperturaHoldout[];
  gastado: boolean;
  minimo_gastado: number;
  examinado: boolean;
}

export function useEstadoExamen(ruta: string) {
  return useQuery({
    queryKey: ["examen", ruta],
    queryFn: async () => {
      const r = await fetch(`/api/resultados/examen?ruta=${encodeURIComponent(ruta)}`);
      if (!r.ok) throw new Error(`la API respondió ${r.status}`);
      return (await r.json()) as EstadoExamen;
    },
  });
}

/** Lo que hay que escribir para confirmar el examen: el id del grafo validado (el de su
 * `estrategia.json`); sin él, el nombre del fichero de la estrategia. Abrir el holdout gasta una
 * parte del activo, así que no basta con un clic. */
export function nombreParaConfirmar(idGrafo: string | undefined, rutaEstrategia: string): string {
  if (idGrafo) return idGrafo;
  const base = rutaEstrategia.split(/[\\/]/).filter(Boolean).at(-1) ?? "";
  return base.replace(/\.json$/i, "");
}

/** El examen se puede lanzar solo si lo escrito es exactamente ese nombre. */
export function confirmaExamen(escrito: string, esperado: string): boolean {
  return esperado.length > 0 && escrito.trim() === esperado;
}

/** Cuenta de las parejas de un lote por veredicto; las que fallaron aparecen aparte. */
export function resumenLote(parejas: Pareja[]): Record<Veredicto | "error", number> {
  const r = { robusto: 0, moderado: 0, fragil: 0, rechazado: 0, error: 0 };
  for (const p of parejas) {
    if (p.veredicto === null) r.error += 1;
    else r[p.veredicto] += 1;
  }
  return r;
}

/** La carpeta de una validación es la de su `informe.json`; el lote guarda la ruta relativa al
 * almacén sin la barra final. */
export function rutaResultado(carpeta: string): string {
  return `/resultados?ruta=${encodeURIComponent(carpeta)}`;
}
