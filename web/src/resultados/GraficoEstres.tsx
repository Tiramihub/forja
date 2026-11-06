import { BarChart, LineChart } from "echarts/charts";
import { GridComponent, TooltipComponent } from "echarts/components";
import * as echarts from "echarts/core";
import { SVGRenderer } from "echarts/renderers";
import { useEffect, useRef, useState } from "react";
import type { Punto } from "./estres";

echarts.use([BarChart, LineChart, GridComponent, TooltipComponent, SVGRenderer]);

/** Los colores del tema vigente, leídos de los tokens: ECharts no entiende `var(--…)`. */
export interface Colores {
  texto: string;
  suave: string;
  borde: string;
  acento: string;
  azul: string;
  morado: string;
  error: string;
  ok: string;
}

function leerColores(): Colores {
  const s = getComputedStyle(document.documentElement);
  const v = (n: string, defecto: string) => s.getPropertyValue(n).trim() || defecto;
  return {
    texto: v("--texto", "#e8e8ea"),
    suave: v("--texto-suave", "#a0a0a8"),
    borde: v("--borde", "#3a3a3d"),
    acento: v("--acento", "#c4ff1b"),
    azul: v("--azul", "#1578f7"),
    morado: v("--morado", "#7834ce"),
    error: v("--error", "#f2495c"),
    ok: v("--ok", "#3fcf6e"),
  };
}

/** Los colores del tema, que se vuelven a leer cuando cambia `data-theme`. */
export function useColores(): Colores {
  const [c, setC] = useState(leerColores);
  useEffect(() => {
    const o = new MutationObserver(() => setC(leerColores()));
    o.observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] });
    return () => o.disconnect();
  }, []);
  return c;
}

export function Grafico({
  opcion,
  alto = 280,
  etiqueta,
}: {
  opcion: Record<string, unknown>;
  alto?: number;
  etiqueta: string;
}) {
  const ref = useRef<HTMLDivElement>(null);
  const grafico = useRef<echarts.ECharts | null>(null);
  useEffect(() => {
    if (!ref.current) return;
    const g = echarts.init(ref.current, undefined, { renderer: "svg" });
    grafico.current = g;
    const cambio = new ResizeObserver(() => g.resize());
    cambio.observe(ref.current);
    return () => {
      cambio.disconnect();
      g.dispose();
      grafico.current = null;
    };
  }, []);
  useEffect(() => {
    grafico.current?.setOption(opcion, true);
  }, [opcion]);
  return <div ref={ref} role="img" aria-label={etiqueta} style={{ height: alto, width: "100%" }} />;
}

/** Una banda entre dos percentiles: dos series apiladas, la de abajo invisible. */
export function banda(
  nombre: string,
  inferior: Punto[],
  superior: Punto[],
  color: string,
  opacidad: number,
) {
  const apilado = `banda-${nombre}`;
  return [
    {
      name: `${nombre}-base`,
      type: "line",
      data: inferior,
      stack: apilado,
      symbol: "none",
      lineStyle: { opacity: 0 },
      silent: true,
    },
    {
      name: nombre,
      type: "line",
      data: superior.map(([t, v], i): Punto => [t, v - (inferior[i]?.[1] ?? v)]),
      stack: apilado,
      symbol: "none",
      lineStyle: { opacity: 0 },
      areaStyle: { color, opacity: opacidad },
      silent: true,
    },
  ];
}

export function ejesComunes(c: Colores) {
  return {
    textStyle: { color: c.suave, fontFamily: "inherit" },
    grid: { left: 56, right: 16, top: 24, bottom: 32 },
  };
}
