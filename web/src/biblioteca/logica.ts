/** Lógica de la biblioteca y del Blueprint, sin React (la prueba Vitest). */
import type { Blueprint, Entrada, PlantillaResumen } from "./api";

export const NOMBRE_FAMILIA: Record<Entrada["familia"], string> = {
  cruce_medias: "Cruce de medias",
  ruptura_donchian: "Ruptura de Donchian",
  reversion_rsi_bollinger: "Reversión con RSI y Bollinger",
  supertrend: "Tendencia con Supertrend",
  ruptura_sesion: "Ruptura del rango de la sesión",
};

export const PASOS: Record<Blueprint["modo"], [string, string][]> = {
  guiado: [
    ["identidad", "Identidad"],
    ["entrada", "Entrada"],
    ["lados", "Lados"],
    ["salidas", "Salidas"],
    ["tamano", "Tamaño"],
    ["test", "Test final"],
  ],
  avanzado: [
    ["identidad", "Identidad"],
    ["frontera", "Frontera operativa"],
    ["largo", "Entrada larga"],
    ["corto", "Entrada corta"],
    ["exclusiones", "Exclusiones"],
    ["salidas", "Salidas"],
    ["tiempo", "Salida por tiempo"],
    ["tamano", "Tamaño"],
    ["test", "Test final"],
  ],
};

export const ENTRADA_INICIAL: Entrada = {
  familia: "cruce_medias",
  media: "ema",
  rapida: 10,
  lenta: 30,
  barras: 20,
  rsi: 14,
  extremo: 30,
  bandas: 20,
  desviaciones: 2,
  st_periodo: 10,
  st_multiplicador: 3,
};

export const BLUEPRINT_INICIAL: Blueprint = {
  modo: "guiado",
  nombre: "Mi estrategia",
  simbolo: "XAUUSD",
  timeframe: "H1",
  lados: "ambos",
  entrada: ENTRADA_INICIAL,
  corto: null,
  exclusiones: { dias: [], desde_hora: 0, hasta_hora: 24, volatilidad: "todas", adx_minimo: null },
  stop_atr: 2,
  objetivo_r: 2,
  trailing_atr: null,
  breakeven_r: null,
  tiempo: "no",
  tiempo_barras: 24,
  cierre_viernes: false,
  riesgo: "porcentaje",
  riesgo_valor: 1,
};

/** Al pasar a guiado se quitan lo que el guiado no tiene (la entrada corta y las exclusiones):
 * la API lo rechazaría. */
export function cambiarModo(bp: Blueprint, modo: Blueprint["modo"]): Blueprint {
  if (modo === bp.modo) return bp;
  if (modo === "avanzado") return { ...bp, modo };
  return { ...bp, modo, corto: null, exclusiones: BLUEPRINT_INICIAL.exclusiones };
}

export interface FiltroBiblioteca {
  origen: "" | "base" | "referencia" | "fondeo";
  perfil: "" | "tendencia" | "reversion";
  compatibles: boolean;
  /** Solo las que no van contra el régimen del activo. */
  regimen?: boolean;
}

export function filtrarPlantillas(ps: PlantillaResumen[], f: FiltroBiblioteca): PlantillaResumen[] {
  return ps.filter(
    (p) =>
      (!f.origen || p.origen === f.origen) &&
      (!f.perfil || p.perfil === f.perfil) &&
      (!f.compatibles || p.compatibilidad === "a_favor" || p.compatibilidad === "neutra") &&
      (!f.regimen || p.compat_regimen === "a_favor" || p.compat_regimen === "neutra"),
  );
}

/** «rechazado» en las dos series sintéticas → una palabra; si no hay reporte, null. */
export function resumenReporte(r: PlantillaResumen["reporte"]): string | null {
  if (!r) return null;
  const v = Object.values(r).filter((x): x is string => !!x);
  if (v.length === 0) return null;
  return new Set(v).size === 1 ? (v[0] ?? null) : v.join(" / ");
}
