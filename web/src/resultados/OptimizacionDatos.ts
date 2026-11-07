/** Lo que trae `resultados.json` de una optimización (`core/flujos/optimizar.py`) y la
 * preparación para pintarlo. Aquí no se calcula nada nuevo: solo se ordena y se formatea lo que
 * ya dejó el núcleo. */

export type Valor = string | number | boolean;
export type ClaseMeseta = "meseta" | "ladera" | "pico";

export interface Candidato {
  valores: Record<string, Valor>;
  prueba_id: number;
  puntuacion: number | null;
  meseta: {
    clase: ClaseMeseta;
    mediana: number | null;
    p10: number | null;
    pct_rentables: number | null;
    vecinos: number;
  };
  metricas?: Record<string, unknown>;
}

export interface Mapa {
  x: string;
  y: string;
  valores_x: Valor[];
  valores_y: Valor[];
  z: (number | null)[][];
}

export interface ResultadosOptimizacion {
  tramo: { desde: string; hasta: string; corte_holdout: string };
  config: { metodo: string; presupuesto: number; finalistas: number; top: number };
  objetivo: { metrica?: string; min_operaciones?: number };
  espacio: { clave: string; valores: Valor[] }[];
  evaluadas_busqueda: number;
  evaluadas: number;
  top: Candidato[];
  candidatos: Candidato[];
  mapas: Mapa[];
  aviso?: string;
  /** Si el núcleo los guarda en el fichero (hoy los lleva el resultado del trabajo). */
  avisos?: string[];
}

export const NOMBRE_METODO: Record<string, string> = {
  auto: "Automático",
  rejilla: "Rejilla completa",
  sobol: "Sobol (muestreo cuasi aleatorio)",
  genetica: "Genético",
  autopro: "Auto-Pro (barrido grueso → fino)",
};

export function esAutoPro(r: ResultadosOptimizacion): boolean {
  return r.config.metodo === "autopro";
}

export function nombreMetodo(metodo: string): string {
  return NOMBRE_METODO[metodo] ?? metodo;
}

/** Cifras a la española; los valores que el núcleo no pudo calcular llegan como null. */
export function cifra(v: number | null | undefined, decimales = 3): string {
  if (v === null || v === undefined || !Number.isFinite(v)) return "—";
  return v.toLocaleString("es-ES", {
    minimumFractionDigits: decimales,
    maximumFractionDigits: decimales,
  });
}

export function porcentaje(v: number | null | undefined): string {
  return v === null || v === undefined || !Number.isFinite(v) ? "—" : `${cifra(v, 0)} %`;
}

export function textoValor(v: Valor): string {
  if (typeof v === "boolean") return v ? "sí" : "no";
  return typeof v === "number" ? v.toLocaleString("es-ES", { maximumFractionDigits: 6 }) : v;
}

export const NOMBRE_CLASE: Record<ClaseMeseta, string> = {
  meseta: "Meseta",
  ladera: "Ladera",
  pico: "Pico",
};

/** Las claves de las exclusiones que añade el Auto-Pro (`core/optimize/autopro.py`): los
 * nodos `excl_dias` y `excl_horas`, y la `direccion` de cada orden. */
export function esExclusion(clave: string): boolean {
  return (
    clave.startsWith("excl_dias.") ||
    clave.startsWith("excl_horas.") ||
    clave.endsWith(".direccion")
  );
}

export interface ValorElegido {
  clave: string;
  texto: string;
}

export function etiquetaExclusion(clave: string): string {
  if (clave.startsWith("excl_dias.")) return `Día: ${clave.slice("excl_dias.".length)}`;
  if (clave === "excl_horas.desde_hora") return "Hora de inicio";
  if (clave === "excl_horas.hasta_hora") return "Hora de fin";
  if (clave.endsWith(".direccion")) return `Lado (${clave.slice(0, -".direccion".length)})`;
  return clave;
}

/** Los valores de las exclusiones que eligió el mejor candidato, en el orden del espacio. */
export function exclusionesOptimizadas(r: ResultadosOptimizacion): ValorElegido[] {
  const mejor = r.top[0];
  if (!mejor) return [];
  return r.espacio
    .filter((d) => esExclusion(d.clave) && d.clave in mejor.valores)
    .map((d) => ({ clave: d.clave, texto: textoValor(mejor.valores[d.clave] as Valor) }));
}

/** Los valores de un candidato sin las exclusiones, que se enseñan aparte. */
export function valoresDeParametros(c: Candidato): ValorElegido[] {
  return Object.entries(c.valores)
    .filter(([k]) => !esExclusion(k))
    .map(([clave, v]) => ({ clave, texto: textoValor(v) }));
}

/** Celdas `[columna, fila, valor]` del mapa de calor y el rango de colores (solo las celdas
 * evaluadas; las vacías no se pintan). */
export function celdasDelMapa(m: Mapa): {
  datos: [number, number, number][];
  min: number;
  max: number;
} {
  const datos: [number, number, number][] = [];
  let min = Infinity;
  let max = -Infinity;
  m.z.forEach((fila, i) =>
    fila.forEach((v, j) => {
      if (v === null || !Number.isFinite(v)) return;
      datos.push([i, j, v]);
      min = Math.min(min, v);
      max = Math.max(max, v);
    }),
  );
  return datos.length ? { datos, min, max } : { datos, min: 0, max: 1 };
}

/** Un corte de la superficie por cada valor del eje y: la puntuación a lo largo de x. */
export function cortesDeSuperficie(m: Mapa): { nombre: string; puntos: (number | null)[] }[] {
  return m.valores_y.map((vy, j) => ({
    nombre: textoValor(vy),
    puntos: m.valores_x.map((_, i) => m.z[i]?.[j] ?? null),
  }));
}

/** Los mapas de los parámetros de la estrategia primero y los de las exclusiones del Auto-Pro
 * después; dentro de cada grupo, el orden del núcleo. */
export function ordenarMapas(mapas: Mapa[]): Mapa[] {
  const propio = (m: Mapa) => (esExclusion(m.x) || esExclusion(m.y) ? 1 : 0);
  return [...mapas].sort((a, b) => propio(a) - propio(b));
}

export function tituloMapa(m: Mapa): string {
  return `${m.x} × ${m.y}`;
}
