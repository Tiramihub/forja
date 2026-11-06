import {
  CandlestickSeries,
  ColorType,
  createChart,
  createSeriesMarkers,
  type IChartApi,
  type ISeriesApi,
  type ISeriesMarkersPluginApi,
  type SeriesMarker,
  type Time,
  type UTCTimestamp,
} from "lightweight-charts";
import { useEffect, useRef } from "react";
import type { Tema } from "../diseno";
import type { VistaPrevia } from "./api";
import { marcas, velas, type Direccion } from "./senales";

/** El canvas de Lightweight Charts no entiende `var(--x)`: se leen los tokens ya resueltos. */
function token(nombre: string): string {
  return getComputedStyle(document.documentElement).getPropertyValue(nombre).trim() || "#888";
}

interface Props {
  vista: VistaPrevia;
  direcciones: Record<string, Direccion>;
  /** Color de cada orden, como nombre de token (`--acento`). */
  colores: Record<string, string>;
  tema: Tema;
}

/** Velas hasta el corte del holdout con las señales de cada orden encima. */
export function GraficoSenales({ vista, direcciones, colores, tema }: Props) {
  const caja = useRef<HTMLDivElement>(null);
  const grafico = useRef<IChartApi | null>(null);
  const serie = useRef<ISeriesApi<"Candlestick"> | null>(null);
  const plugin = useRef<ISeriesMarkersPluginApi<Time> | null>(null);
  const tramo = useRef(""); // primera barra y número de barras de lo que se ve

  useEffect(() => {
    if (!caja.current) return;
    const g = createChart(caja.current, {
      autoSize: true,
      timeScale: { timeVisible: true, secondsVisible: false },
      rightPriceScale: { borderVisible: false },
      localization: { locale: "es-ES" },
    });
    serie.current = g.addSeries(CandlestickSeries, { borderVisible: false });
    plugin.current = createSeriesMarkers(serie.current, []);
    grafico.current = g;
    return () => {
      g.remove();
      grafico.current = null;
      serie.current = null;
      plugin.current = null;
    };
  }, []);

  useEffect(() => {
    grafico.current?.applyOptions({
      layout: {
        background: { type: ColorType.Solid, color: token("--panel") },
        textColor: token("--texto-suave"),
        fontFamily: token("--fuente"),
      },
      grid: {
        vertLines: { color: token("--panel-2") },
        horzLines: { color: token("--panel-2") },
      },
      timeScale: { borderColor: token("--borde") },
    });
    serie.current?.applyOptions({
      upColor: token("--ok"),
      downColor: token("--error"),
      wickUpColor: token("--ok"),
      wickDownColor: token("--error"),
    });
  }, [tema]);

  useEffect(() => {
    if (!serie.current || !plugin.current) return;
    serie.current.setData(
      velas(vista).map((v) => ({ ...v, time: v.time as UTCTimestamp })),
    );
    const resueltos = Object.fromEntries(
      Object.entries(colores).map(([orden, t]) => [orden, token(t)]),
    );
    // Cambia la ventana o el símbolo: se enseñan todas las barras. Editar el grafo no mueve la vista.
    const nuevo = `${vista.ts[0] ?? ""}-${vista.ts.length}`;
    if (nuevo !== tramo.current) {
      tramo.current = nuevo;
      grafico.current?.timeScale().fitContent();
    }
    plugin.current.setMarkers(
      marcas(vista, direcciones, resueltos).map(
        (m) => ({ ...m, time: m.time as UTCTimestamp }) as SeriesMarker<Time>,
      ),
    );
  }, [vista, direcciones, colores, tema]);

  return <div ref={caja} className="grafico-senales" aria-label="Velas con las señales" />;
}
