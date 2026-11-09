/** El estudio del Quant Lab (`estudio.json` de `forja quantlab`) y la búsqueda de la ingeniería
 * inversa (`inversa.json`), y lo que las pantallas calculan con ellos. Las reglas están en
 * `docs/quantlab.md`. */

export type VeredictoQuantLab = "real" | "fina" | "fragil" | "sobreajustada" | "sin_ventaja";

export interface Distribucion {
  n: number;
  media: number | null;
  mediana: number | null;
  acierto: number | null;
  p25: number | null;
  p75: number | null;
}

export interface Horizonte {
  barras: number;
  senal: Distribucion;
  base_media: number | null;
  base_acierto: number | null;
  ventaja: number | null;
  ventaja_acierto: number | null;
  p: number;
  percentil: number;
}

export interface Tramo {
  nombre: string;
  n: number;
  media: number | null;
  base_media: number | null;
  ventaja: number | null;
  p: number | null;
}

export interface SalidasPropuestas {
  mae_ganadoras_p75: number;
  mfe_ganadoras_p50: number;
  mae_perdedoras_p50: number;
  stop_atr: number;
  objetivo_atr: number;
}

export interface Estudio {
  direccion: number;
  horizontes: Horizonte[];
  contexto: {
    barras: number;
    senales: number;
    frecuencia_pct: number;
    por_hora: Record<string, number>;
    por_dia_semana: Record<string, number>;
    desde: number;
    hasta: number;
  };
  is_oos: Tramo[];
  por_anio: Tramo[];
  por_regimen: Tramo[];
  estabilidad: number;
  salidas: SalidasPropuestas | null;
  proyeccion: {
    barras: number[];
    senal_media: (number | null)[];
    senal_p25: (number | null)[];
    senal_p75: (number | null)[];
    base_media: (number | null)[];
  };
  coste: number;
  n_variantes: number;
  principal: number;
  p_corregido: number;
  veredicto: VeredictoQuantLab;
  edge_score: number;
  explicacion: string[];
}

export interface DatosEstudio {
  estrategia: string;
  nombre: string;
  estrategia_ruta: string;
  grafo: unknown;
  puertos: string[];
  simbolo: string;
  timeframe: string;
  dataset_id: string;
  corte: string;
  direccion: "largo" | "corto";
  modo: string | null;
  diversidad: { n_senales: number; n_efectivo: number; correlaciones: number[][] } | null;
  estudio: Estudio;
  prueba_id: number;
  familia: string;
  avisos: string[];
  aviso: string;
}

export interface DatosInversa {
  estrategia: string;
  nombre: string;
  estrategia_ruta: string;
  puerto: string;
  simbolo: string;
  timeframe: string;
  corte: string;
  marcas: string[];
  tolerancia: number;
  probadas: number;
  mejores: {
    params: Record<string, number | string>;
    f1: number;
    precision: number;
    exhaustividad: number;
    senales: number;
  }[];
  pruebas_en_familia: number;
  avisos: string[];
  aviso: string;
}

export const NOMBRE_VEREDICTO: Record<VeredictoQuantLab, string> = {
  real: "Real",
  fina: "Fina",
  fragil: "Frágil",
  sobreajustada: "Sobreajustada",
  sin_ventaja: "Sin ventaja",
};

/** El nivel del aviso del veredicto: solo «real» es buena noticia, y aun así no promete nada. */
export function nivelVeredicto(v: VeredictoQuantLab): "info" | "advertencia" | "error" {
  if (v === "real") return "info";
  if (v === "sin_ventaja" || v === "sobreajustada") return "error";
  return "advertencia";
}

export const DIAS = ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo"];

/** Un retorno (fracción) en %, con signo y los decimales justos para retornos de minutos. */
export function pct(x: number | null | undefined, decimales = 3, signo = false): string {
  if (x === null || x === undefined || !Number.isFinite(x)) return "—";
  const v = (100 * x).toFixed(decimales);
  return `${signo && x > 0 ? "+" : ""}${v.replace(".", ",")} %`;
}

export function valorP(p: number | null | undefined): string {
  if (p === null || p === undefined || !Number.isFinite(p)) return "—";
  return p < 0.001 ? "< 0,001" : p.toFixed(3).replace(".", ",");
}

/** El horizonte del veredicto. */
export function principal(e: Estudio): Horizonte | undefined {
  return e.horizontes.find((h) => h.barras === e.principal) ?? e.horizontes[0];
}

/** Las filas del radar: la señal frente a la tasa base en cada horizonte. */
export function filasRadar(e: Estudio) {
  return e.horizontes
    .filter((h) => h.senal.n > 0)
    .map((h) => ({
      barras: h.barras,
      acierto: h.senal.acierto,
      base: h.base_acierto,
      diferencia: h.ventaja_acierto,
      media: h.senal.media,
      base_media: h.base_media,
      ventaja: h.ventaja,
      p: h.p,
      principal: h.barras === e.principal,
    }));
}

/** Las 24 horas del bróker, con las que no tienen señales a 0, para el histograma. */
export function serieHoras(porHora: Record<string, number>): number[] {
  return Array.from({ length: 24 }, (_, h) => porHora[String(h)] ?? 0);
}

/** Las marcas de la ingeniería inversa que escribe el usuario: una por línea, o separadas por
 * comas o espacios. Se quitan las vacías y las repetidas, en orden. */
export function leerMarcas(texto: string): string[] {
  const vistas = new Set<string>();
  const salida: string[] = [];
  for (const parte of texto.split(/[\s,;]+/)) {
    const x = parte.trim();
    if (x && !vistas.has(x)) {
      vistas.add(x);
      salida.push(x);
    }
  }
  return salida;
}
