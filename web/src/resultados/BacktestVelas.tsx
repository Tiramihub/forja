import { useQuery } from "@tanstack/react-query";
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
import { useEffect, useRef, useState } from "react";
import { Aviso } from "../diseno";
import {
  aSegundos,
  iso,
  marcasOperaciones,
  type Operacion,
} from "./BacktestDatos";
import { leerPaleta, useTemaDocumento } from "./BacktestGrafico";

/** Lo que devuelve `GET /api/resultados/velas` (nunca pasa del corte del holdout). */
interface VelasResultado {
  tf: string;
  ts: number[];
  o: number[];
  h: number[];
  l: number[];
  c: number[];
  recortado: boolean;
  corte_holdout: string;
}

const BARRAS = 1500;
const PASO_POR_DEFECTO_NS = 15 * 60 * 1e9;

async function pedir(
  carpeta: string,
  desde: number | null,
): Promise<VelasResultado> {
  const q = new URLSearchParams({ ruta: carpeta, maximo: String(BARRAS) });
  if (desde !== null) q.set("desde", String(Math.max(0, Math.round(desde))));
  const r = await fetch(`/api/resultados/velas?${q.toString()}`);
  if (!r.ok) {
    let detalle = `la API respondió ${r.status}`;
    try {
      const d = ((await r.json()) as { detail?: unknown }).detail;
      if (typeof d === "string") detalle = d;
    } catch {
      /* sin cuerpo JSON */
    }
    throw new Error(detalle);
  }
  return (await r.json()) as VelasResultado;
}

/** Velas del tramo del backtest con las operaciones encima: flecha en cada entrada y círculo en
 * cada salida (verde si ganó, rojo si perdió). Se navega por páginas de 1500 barras o saltando a
 * una operación. */
export function BacktestVelas({
  carpeta,
  ops,
}: {
  carpeta: string;
  ops: Operacion[];
}) {
  const [desde, setDesde] = useState<number | null>(null);
  const datos = useQuery({
    queryKey: ["velas", carpeta, desde],
    queryFn: () => pedir(carpeta, desde),
    staleTime: Infinity,
  });
  const caja = useRef<HTMLDivElement>(null);
  const grafico = useRef<IChartApi | null>(null);
  const serie = useRef<ISeriesApi<"Candlestick"> | null>(null);
  const plugin = useRef<ISeriesMarkersPluginApi<Time> | null>(null);
  const tema = useTemaDocumento();
  const v = datos.data;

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
    const p = leerPaleta();
    grafico.current?.applyOptions({
      layout: {
        background: { type: ColorType.Solid, color: p.fondo },
        textColor: p.suave,
      },
      grid: { vertLines: { color: p.panel2 }, horzLines: { color: p.panel2 } },
      timeScale: { borderColor: p.borde },
    });
    serie.current?.applyOptions({
      upColor: p.ok,
      downColor: p.error,
      wickUpColor: p.ok,
      wickDownColor: p.error,
    });
  }, [tema]);

  useEffect(() => {
    if (!serie.current || !plugin.current || !v) return;
    const p = leerPaleta();
    serie.current.setData(
      v.ts.map((t, i) => ({
        time: aSegundos(t) as UTCTimestamp,
        open: v.o[i] ?? NaN,
        high: v.h[i] ?? NaN,
        low: v.l[i] ?? NaN,
        close: v.c[i] ?? NaN,
      })),
    );
    const primero = v.ts[0];
    const ultimo = v.ts[v.ts.length - 1];
    const marcas =
      primero === undefined || ultimo === undefined
        ? []
        : marcasOperaciones(
            ops,
            { largo: p.azul, corto: p.acento, gana: p.ok, pierde: p.error },
            aSegundos(primero),
            aSegundos(ultimo),
          );
    plugin.current.setMarkers(
      marcas.map((m) => ({ ...m }) as SeriesMarker<Time>),
    );
    grafico.current?.timeScale().fitContent();
  }, [v, ops, tema]);

  const paso =
    v && v.ts.length > 1
      ? ((v.ts[v.ts.length - 1] as number) - (v.ts[0] as number)) /
        (v.ts.length - 1)
      : PASO_POR_DEFECTO_NS;
  const primero = v?.ts[0];
  const ultimo = v?.ts[v.ts.length - 1];

  return (
    <div className="backtest-velas">
      <div className="backtest-velas-barra">
        <button
          type="button"
          className="herramienta"
          onClick={() => setDesde(null)}
        >
          Inicio
        </button>
        <button
          type="button"
          className="herramienta"
          disabled={primero === undefined || desde === null}
          onClick={() =>
            primero !== undefined &&
            setDesde(Math.max(0, primero - BARRAS * paso))
          }
        >
          ← Anteriores
        </button>
        <button
          type="button"
          className="herramienta"
          disabled={!v?.recortado || ultimo === undefined}
          onClick={() => ultimo !== undefined && setDesde(ultimo + 1)}
        >
          Siguientes →
        </button>
        <label className="backtest-ir">
          Ir a la operación
          <select
            value=""
            onChange={(e) => {
              const o = ops[Number(e.target.value)];
              if (o) setDesde(o.entrada_ts - 100 * paso);
            }}
          >
            <option value="" disabled>
              n.º…
            </option>
            {ops.slice(0, 500).map((o, i) => (
              <option key={i} value={i}>
                {i + 1} · {iso(o.entrada_ts)}
              </option>
            ))}
          </select>
        </label>
        {v && primero !== undefined && ultimo !== undefined && (
          <span className="cifras backtest-velas-rango">
            {v.tf} · {iso(primero)} a {iso(ultimo)}
          </span>
        )}
      </div>
      {datos.isError && (
        <Aviso nivel="error">
          {datos.error instanceof Error
            ? datos.error.message
            : String(datos.error)}
        </Aviso>
      )}
      {v && !v.ts.length && (
        <p className="backtest-vacio">No hay velas en este tramo.</p>
      )}
      <div
        ref={caja}
        className="backtest-velas-grafico"
        aria-label="Velas con las operaciones"
      />
      <p className="backtest-nota">
        Flecha: entrada (azul, larga; acento, corta). Círculo: salida (verde
        ganó, rojo perdió). Las velas llegan como mucho al corte del holdout (
        {v ? v.corte_holdout.slice(0, 10) : "…"}).
      </p>
    </div>
  );
}
