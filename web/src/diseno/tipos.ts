/** Tipos de puerto del grafo; espejo de `core/graph/tipos.py`. */
export const TIPOS_PUERTO = [
  "serie",
  "senal",
  "evento",
  "precio",
  "tamano",
  "entero",
  "orden",
] as const;

export type TipoPuerto = (typeof TIPOS_PUERTO)[number];

export const ETIQUETA_TIPO: Record<TipoPuerto, string> = {
  serie: "Serie",
  senal: "Señal",
  evento: "Evento",
  precio: "Precio",
  tamano: "Tamaño",
  entero: "Entero",
  orden: "Orden",
};

/** Referencia CSS del color de un tipo de puerto. */
export function colorTipo(tipo: TipoPuerto): string {
  return `var(--puerto-${tipo})`;
}

export const VEREDICTOS = ["robusto", "moderado", "fragil", "rechazado"] as const;
export type Veredicto = (typeof VEREDICTOS)[number];
