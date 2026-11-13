/** Lo que lee la pantalla de una campaña (`campana.json`, plan de la fase 9). */

export interface Hipotesis {
  id: string;
  simbolo: string;
  tf: string;
  seccion: string;
  patron: string;
  /** Fase 12: las barras del retorno medido (1 si no lo dice). */
  horizonte?: number;
  direccion: number;
  descubrimiento: { ventaja: number | null; q: number; n: number };
  confirmacion: {
    ventaja: number | null;
    q: number;
    bruto: number | null;
    coste: number | null;
    n: number;
    /** Fase 11: la parte de sus barras con el spread anómalo (solo se marca). */
    anomalos?: number;
    sospechosa?: boolean;
  };
  confirmada: boolean;
  cubre_coste: boolean;
  estrategia?: string;
  validacion?: {
    veredicto: string | null;
    motivos?: string[];
    carpeta?: string;
    candidata?: boolean;
    error?: string;
  };
}

export interface DatosCampana {
  huella: string;
  activos: string[];
  tfs: string[];
  reparto: number;
  margen_coste: number;
  embudo: Record<string, number>;
  hipotesis: Hipotesis[];
  coherentes: {
    tf: string;
    seccion: string;
    patron: string;
    horizonte?: number;
    direccion: number;
    activos: string[];
  }[];
  avisos: string[];
}

export interface ResumenCampana {
  carpeta: string;
  modo?: string;
  huella: string;
  activos: number;
  tfs: string[];
  embudo: Record<string, number>;
  actualizada: string;
}

export const ETAPAS: [string, string][] = [
  ["mirados", "Patrones mirados"],
  ["significativos", "Significativos tras Benjamini-Hochberg (toda la campaña)"],
  ["hipotesis", "Hipótesis: significativos y estables en los tres tercios"],
  ["confirmadas", "Confirmadas en el tramo siguiente"],
  ["cubren_coste", "Cubren el coste"],
  ["validadas", "Validadas con la suite completa"],
  ["candidatas", "Candidatas al examen (robusta o moderada)"],
];

const VEREDICTOS: Record<string, string> = {
  robusto: "Robusta",
  moderado: "Moderada",
  fragil: "Frágil",
  rechazado: "Rechazada",
};

export function lado(h: Pick<Hipotesis, "direccion">): string {
  return h.direccion > 0 ? "largo" : "corto";
}

/** El veredicto de la validación, o por qué no la hay. */
export function nombreVeredicto(h: Hipotesis): string {
  if (h.validacion?.veredicto) return VEREDICTOS[h.validacion.veredicto] ?? h.validacion.veredicto;
  if (h.validacion?.error) return "Error";
  if (!h.confirmada) return "No confirmada";
  if (!h.cubre_coste) return "No cubre el coste";
  return "Sin validar";
}
