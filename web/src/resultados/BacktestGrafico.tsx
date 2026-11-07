import {
  BarChart,
  HeatmapChart,
  LineChart,
  ScatterChart,
} from "echarts/charts";
import {
  DataZoomComponent,
  GridComponent,
  MarkLineComponent,
  TooltipComponent,
  VisualMapComponent,
} from "echarts/components";
import {
  init,
  use as registrar,
  type ECharts,
  type EChartsCoreOption,
} from "echarts/core";
import { CanvasRenderer } from "echarts/renderers";
import { useEffect, useRef, useState } from "react";

registrar([
  BarChart,
  HeatmapChart,
  LineChart,
  ScatterChart,
  DataZoomComponent,
  GridComponent,
  MarkLineComponent,
  TooltipComponent,
  VisualMapComponent,
  CanvasRenderer,
]);

/** Los tokens ya resueltos: el canvas no entiende `var(--x)`. */
export interface PaletaGrafico {
  texto: string;
  suave: string;
  borde: string;
  panel2: string;
  fondo: string;
  ok: string;
  error: string;
  acento: string;
  azul: string;
}

export function leerPaleta(): PaletaGrafico {
  const s = getComputedStyle(document.documentElement);
  const t = (n: string) => s.getPropertyValue(n).trim() || "#888";
  return {
    texto: t("--texto"),
    suave: t("--texto-suave"),
    borde: t("--borde"),
    panel2: t("--panel-2"),
    fondo: t("--panel"),
    ok: t("--ok"),
    error: t("--error"),
    acento: t("--acento"),
    azul: t("--azul"),
  };
}

/** El tema vigente de la página, aunque lo cambie otro componente (el marco): se vigila el
 * atributo `data-theme` del documento. */
export function useTemaDocumento(): string {
  const leer = () => document.documentElement.dataset.theme ?? "oscuro";
  const [tema, setTema] = useState(leer);
  useEffect(() => {
    const o = new MutationObserver(() => setTema(leer()));
    o.observe(document.documentElement, {
      attributes: true,
      attributeFilter: ["data-theme"],
    });
    return () => o.disconnect();
  }, []);
  return tema;
}

/** Ejes y tooltip con los colores del tema, para no repetirlos en cada gráfico. */
export function ejeBase(p: PaletaGrafico) {
  return {
    axisLine: { lineStyle: { color: p.borde } },
    axisLabel: { color: p.suave },
    splitLine: { lineStyle: { color: p.panel2 } },
    nameTextStyle: { color: p.suave },
  };
}

export function tooltipBase(p: PaletaGrafico) {
  return {
    backgroundColor: p.fondo,
    borderColor: p.borde,
    textStyle: { color: p.texto },
  };
}

interface Props {
  /** Construye la opción con la paleta del tema vigente. */
  opcion: (paleta: PaletaGrafico) => EChartsCoreOption;
  etiqueta: string;
  alto?: number;
}

/** Un gráfico de ECharts que se redibuja al cambiar de tema y de tamaño. */
export function BacktestGrafico({ opcion, etiqueta, alto = 300 }: Props) {
  const caja = useRef<HTMLDivElement>(null);
  const grafico = useRef<ECharts | null>(null);
  const tema = useTemaDocumento();

  useEffect(() => {
    if (!caja.current) return;
    const g = init(caja.current, undefined, { renderer: "canvas" });
    grafico.current = g;
    const o = new ResizeObserver(() => g.resize());
    o.observe(caja.current);
    return () => {
      o.disconnect();
      g.dispose();
      grafico.current = null;
    };
  }, []);

  useEffect(() => {
    // Con el tema recién cambiado, los tokens ya valen los nuevos (el atributo cambia antes).
    grafico.current?.setOption(opcion(leerPaleta()), true);
  }, [opcion, tema]);

  return (
    <div
      ref={caja}
      role="img"
      aria-label={etiqueta}
      className="backtest-grafico"
      style={{ height: alto }}
    />
  );
}
