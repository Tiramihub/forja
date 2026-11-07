/** Lógica de las pantallas de proyectos, datos y ajustes, sin React (la prueba Vitest). */
import type { Ajustes, Calidad, MercadoDescarga, ResumenEstrategia } from "./api";

/** «2026-11-07T15:16:49+00:00» o «…Z» → «2026-11-07 15:16». */
export function fechaCorta(iso: string | null | undefined): string {
  if (!iso) return "—";
  return iso.replace("T", " ").slice(0, 16);
}

export function miles(n: number | null | undefined): string {
  return n === null || n === undefined ? "—" : n.toLocaleString("es-ES");
}

/** Las estrategias con actividad más reciente primero. */
export function porActividad(es: ResumenEstrategia[]): ResumenEstrategia[] {
  return [...es].sort((a, b) => b.ultima_actividad.localeCompare(a.ultima_actividad));
}

export interface FiltroMercados {
  texto: string;
  prioridad: 0 | 1 | 2 | 3; // 0: todas
  fuente: "" | "dukascopy" | "binance";
  pendientes: boolean;
}

export const FILTRO_INICIAL: FiltroMercados = {
  texto: "",
  prioridad: 0,
  fuente: "",
  pendientes: false,
};

export function filtrarMercados(ms: MercadoDescarga[], f: FiltroMercados): MercadoDescarga[] {
  const t = f.texto.trim().toLowerCase();
  return ms.filter(
    (m) =>
      (!t || m.simbolo.toLowerCase().includes(t) || m.descripcion.toLowerCase().includes(t)) &&
      (f.prioridad === 0 || m.prioridad <= f.prioridad) &&
      (!f.fuente || m.fuente === f.fuente) &&
      (!f.pendientes || !m.descargado),
  );
}

export type Nivel = "ok" | "aviso" | "error";

export interface LineaCalidad {
  nombre: string;
  valor: string;
  nivel: Nivel;
  detalle?: string;
}

/** Las líneas del reporte de calidad (§4). Detecta y avisa; Forja nunca corrige los datos. Los
 * niveles son solo para leerlo de un vistazo: la descarga para con sus propias alertas. */
export function lineasCalidad(c: Calidad): LineaCalidad[] {
  const lineas: LineaCalidad[] = [];
  const filas = Math.max(1, c.filas ?? 0);
  if (c.cobertura_pct !== undefined && c.cobertura_pct !== null) {
    lineas.push({
      nombre: "Cobertura",
      valor: `${c.cobertura_pct.toLocaleString("es-ES", { maximumFractionDigits: 1 })} %`,
      nivel: c.cobertura_pct < 90 ? "aviso" : "ok",
      detalle: "Barras sobre las esperadas en días laborables (24/7 puede pasar del 100 %).",
    });
  }
  if (c.huecos) {
    lineas.push({
      nombre: "Huecos dentro del día",
      valor: `${miles(c.huecos.numero)} (${miles(c.huecos.barras_que_faltan)} barras)`,
      nivel: c.huecos.barras_que_faltan / filas > 0.01 ? "aviso" : "ok",
      detalle: c.huecos.mayores
        .slice(0, 3)
        .map((h) => `${fechaCorta(h.desde)}: ${miles(h.barras)}`)
        .join(" · "),
    });
  }
  if (c.huecos_largos) {
    lineas.push({
      nombre: "Huecos de más de 3,5 días",
      valor: miles(c.huecos_largos.numero),
      nivel: c.huecos_largos.numero > 0 ? "aviso" : "ok",
      detalle: c.huecos_largos.desde.slice(0, 3).map(fechaCorta).join(" · "),
    });
  }
  const conteos: [keyof Calidad, string, Nivel][] = [
    ["ohlc_incoherente", "OHLC incoherente", "error"],
    ["precios_cero", "Precios cero", "error"],
    ["ask_incoherente", "Ask incoherente", "aviso"],
    ["saltos_anomalos", "Saltos anómalos", "aviso"],
  ];
  for (const [clave, nombre, peor] of conteos) {
    const v = c[clave] as { numero: number; ejemplos: string[] } | undefined;
    if (!v) continue;
    lineas.push({
      nombre,
      valor: miles(v.numero),
      nivel: v.numero > 0 ? peor : "ok",
      detalle: v.ejemplos.slice(0, 3).map(fechaCorta).join(" · "),
    });
  }
  if (c.barras_fin_de_semana !== undefined) {
    lineas.push({
      nombre: "Barras en fin de semana",
      valor: miles(c.barras_fin_de_semana),
      nivel: "ok",
    });
  }
  return lineas;
}

/** El spread medio por hora del bróker, en el orden de las horas, para el gráfico. */
export function spreadPorHora(c: Calidad): { horas: string[]; valores: (number | null)[] } {
  const s = c.spread_medio_por_hora ?? {};
  const horas = Object.keys(s).sort();
  return { horas, valores: horas.map((h) => s[h] ?? null) };
}

/** Las opciones de coste con que la interfaz lanza un backtest: las de los ajustes, explícitas,
 * para que el manifiesto las guarde y el CLI siga igual. Nunca «sin costes». */
export function costesBacktest(a: Ajustes | undefined): Record<string, unknown> {
  if (!a) return {};
  const o: Record<string, unknown> = { slippage: a.slippage, capital: a.capital };
  if (a.slippage_valor !== null) o.slippage_valor = a.slippage_valor;
  return o;
}

/** El texto de la carpeta de un resultado para la ruta de `/resultados`. */
export function rutaResultado(carpeta: string): string {
  return `/resultados?ruta=${encodeURIComponent(`resultados/${carpeta}`)}`;
}
