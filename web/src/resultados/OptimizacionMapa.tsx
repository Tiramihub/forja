import { HeatmapChart, LineChart } from "echarts/charts";
import {
  GridComponent,
  LegendComponent,
  TooltipComponent,
  VisualMapComponent,
} from "echarts/components";
import * as echarts from "echarts/core";
import { CanvasRenderer } from "echarts/renderers";
import { useEffect, useRef, useState } from "react";
import {
  celdasDelMapa,
  cifra,
  cortesDeSuperficie,
  textoValor,
  tituloMapa,
  type Mapa,
} from "./OptimizacionDatos";

echarts.use([
  HeatmapChart,
  LineChart,
  GridComponent,
  LegendComponent,
  TooltipComponent,
  VisualMapComponent,
  CanvasRenderer,
]);

interface Colores {
  texto: string;
  suave: string;
  borde: string;
  panel: string;
  error: string;
  ok: string;
  serie: string[];
}

function leerColores(): Colores {
  const css = getComputedStyle(document.documentElement);
  const v = (n: string) => css.getPropertyValue(n).trim();
  return {
    texto: v("--texto"),
    suave: v("--texto-suave"),
    borde: v("--borde"),
    panel: v("--panel"),
    error: v("--error"),
    ok: v("--ok"),
    serie: [
      v("--azul"),
      v("--morado"),
      v("--acento"),
      v("--aviso"),
      v("--puerto-precio"),
      v("--puerto-tamano"),
    ],
  };
}

/** Los colores del tema vigente; se vuelven a leer al cambiar de tema. */
function useColores(): Colores {
  const [colores, setColores] = useState(leerColores);
  useEffect(() => {
    const obs = new MutationObserver(() => setColores(leerColores()));
    obs.observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] });
    return () => obs.disconnect();
  }, []);
  return colores;
}

type Pintar = (c: Colores) => echarts.EChartsCoreOption;

function Grafico({ pintar, etiqueta }: { pintar: Pintar; etiqueta: string }) {
  const caja = useRef<HTMLDivElement>(null);
  const colores = useColores();
  useEffect(() => {
    const el = caja.current;
    if (!el) return;
    const g = echarts.init(el);
    g.setOption(pintar(colores));
    const ajustar = () => g.resize();
    window.addEventListener("resize", ajustar);
    return () => {
      window.removeEventListener("resize", ajustar);
      g.dispose();
    };
  }, [pintar, colores]);
  return <div ref={caja} className="optimizacion-grafico" role="img" aria-label={etiqueta} />;
}

/** Mapa de calor de dos parámetros: la mejor puntuación con cada par de valores. */
export function MapaDeCalor({ mapa }: { mapa: Mapa }) {
  const { datos, min, max } = celdasDelMapa(mapa);
  const pintar: Pintar = (c) => ({
    backgroundColor: "transparent",
    textStyle: { color: c.texto },
    tooltip: {
      position: "top",
      formatter: (p: { value: [number, number, number] }) =>
        `${mapa.x} = ${textoValor(mapa.valores_x[p.value[0]] ?? "")}<br>${mapa.y} = ${textoValor(
          mapa.valores_y[p.value[1]] ?? "",
        )}<br>Objetivo: ${cifra(p.value[2])}`,
    },
    grid: { left: 70, right: 20, top: 16, bottom: 84 },
    xAxis: {
      type: "category",
      data: mapa.valores_x.map(textoValor),
      name: mapa.x,
      nameLocation: "middle",
      nameGap: 30,
      axisLine: { lineStyle: { color: c.borde } },
      axisLabel: { color: c.suave },
    },
    yAxis: {
      type: "category",
      data: mapa.valores_y.map(textoValor),
      name: mapa.y,
      nameLocation: "middle",
      nameGap: 52,
      axisLine: { lineStyle: { color: c.borde } },
      axisLabel: { color: c.suave },
    },
    visualMap: {
      min,
      max,
      calculable: true,
      orient: "horizontal",
      left: "center",
      bottom: 0,
      inRange: { color: [c.error, c.panel, c.ok] },
      textStyle: { color: c.suave },
    },
    series: [{ type: "heatmap", data: datos, itemStyle: { borderColor: c.panel, borderWidth: 1 } }],
  });
  return <Grafico pintar={pintar} etiqueta={`Mapa de calor ${tituloMapa(mapa)}`} />;
}

/** La superficie vista de lado: un corte por cada valor del segundo parámetro. */
export function Superficie({ mapa }: { mapa: Mapa }) {
  const cortes = cortesDeSuperficie(mapa);
  const pintar: Pintar = (c) => ({
    backgroundColor: "transparent",
    textStyle: { color: c.texto },
    tooltip: { trigger: "axis", valueFormatter: (v: unknown) => cifra(v as number | null) },
    legend: {
      type: "scroll",
      bottom: 0,
      textStyle: { color: c.suave },
      formatter: (n: string) => `${mapa.y} = ${n}`,
    },
    grid: { left: 70, right: 20, top: 16, bottom: 84 },
    xAxis: {
      type: "category",
      data: mapa.valores_x.map(textoValor),
      name: mapa.x,
      nameLocation: "middle",
      nameGap: 30,
      axisLine: { lineStyle: { color: c.borde } },
      axisLabel: { color: c.suave },
    },
    yAxis: {
      type: "value",
      name: "Objetivo",
      scale: true,
      splitLine: { lineStyle: { color: c.borde } },
      axisLabel: { color: c.suave },
    },
    series: cortes.map((corte, k) => ({
      type: "line",
      name: corte.nombre,
      data: corte.puntos,
      showSymbol: corte.puntos.length < 40,
      connectNulls: false,
      lineStyle: { color: c.serie[k % c.serie.length] },
      itemStyle: { color: c.serie[k % c.serie.length] },
    })),
  });
  return <Grafico pintar={pintar} etiqueta={`Superficie ${tituloMapa(mapa)}`} />;
}
