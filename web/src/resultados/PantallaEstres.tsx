import { useMemo } from "react";
import { AnilloMetrica, Aviso, Panel, Tabla, type Columna } from "../diseno";
import { tiene, useFichero, type Carpeta } from "./datos";
import {
  AVISO_ESTRES,
  bandasEnFechas,
  histograma,
  numero,
  type DatosDiseno,
  type DatosEstres,
  type Percentiles,
} from "./estres";
import { banda, Grafico, useColores, ejesComunes, type Colores } from "./GraficoEstres";
import "./estres.css";

const NIVELES = ["p5", "p25", "p50", "p75", "p95"] as const;

function opcionEquity(d: DatosEstres, c: Colores) {
  const b = bandasEnFechas(d.inicio, d.bandas_equity);
  return {
    ...ejesComunes(c),
    xAxis: { type: "time", axisLine: { lineStyle: { color: c.borde } } },
    yAxis: {
      type: "value",
      scale: true,
      name: "equity",
      splitLine: { lineStyle: { color: c.borde, opacity: 0.4 } },
    },
    series: [
      ...banda("p5-p95", b.p5, b.p95, c.azul, 0.18),
      ...banda("p25-p75", b.p25, b.p75, c.azul, 0.3),
      {
        name: "mediana",
        type: "line",
        data: b.p50,
        symbol: "none",
        lineStyle: { color: c.acento, width: 2 },
      },
    ],
  };
}

function opcionPrecio(d: DatosEstres, c: Colores) {
  const b = bandasEnFechas(d.inicio, d.bandas_precio);
  return {
    ...ejesComunes(c),
    xAxis: { type: "time", axisLine: { lineStyle: { color: c.borde } } },
    yAxis: {
      type: "value",
      scale: true,
      name: "precio",
      splitLine: { lineStyle: { color: c.borde, opacity: 0.4 } },
    },
    series: [
      {
        name: "histórico real",
        type: "line",
        data: d.historico,
        symbol: "none",
        lineStyle: { color: c.texto, width: 1.5 },
      },
      ...banda("p5-p95", b.p5, b.p95, c.morado, 0.18),
      ...banda("p25-p75", b.p25, b.p75, c.morado, 0.3),
      {
        name: "mediana simulada",
        type: "line",
        data: b.p50,
        symbol: "none",
        lineStyle: { color: c.acento, width: 2, type: "dashed" },
      },
    ],
  };
}

function opcionHistograma(valores: number[], c: Colores, color: string, nombre: string) {
  const h = histograma(valores, 24);
  return {
    ...ejesComunes(c),
    tooltip: { trigger: "item", confine: true },
    xAxis: {
      type: "category",
      data: h.cajas.map((x) => numero((x.desde + x.hasta) / 2, 0)),
      axisLine: { lineStyle: { color: c.borde } },
      name: nombre,
    },
    yAxis: {
      type: "value",
      name: "caminos",
      splitLine: { lineStyle: { color: c.borde, opacity: 0.4 } },
    },
    series: [
      {
        type: "bar",
        data: h.cajas.map((x) => ({
          value: x.n,
          itemStyle: { color: nombre === "neto" && x.hasta <= 0 ? c.error : color },
        })),
        barCategoryGap: "8%",
      },
    ],
  };
}

const COLUMNAS: Columna<{ nombre: string; p: Percentiles; unidad: string }>[] = [
  { clave: "m", titulo: "Medida", celda: (f) => f.nombre },
  ...NIVELES.map((n) => ({
    clave: n,
    titulo: n.replace("p", "P"),
    numerica: true,
    celda: (f: { p: Percentiles; unidad: string }) => `${numero(f.p[n])}${f.unidad}`,
  })),
];

export function PantallaEstres({ carpeta }: { carpeta: Carpeta }) {
  const c = useColores();
  const hay = tiene(carpeta, "estres.json");
  const datos = useFichero<DatosEstres>(carpeta.carpeta, "estres.json", hay);
  const hayDiseno = tiene(carpeta, "diseno.json");
  const diseno = useFichero<DatosDiseno>(carpeta.carpeta, "diseno.json", hayDiseno);
  const d = datos.data;
  const equity = useMemo(() => (d ? opcionEquity(d, c) : null), [d, c]);
  const precio = useMemo(() => (d ? opcionPrecio(d, c) : null), [d, c]);
  const netos = useMemo(() => (d ? opcionHistograma(d.netos, c, c.azul, "neto") : null), [d, c]);
  const caidas = useMemo(
    () => (d ? opcionHistograma(d.dd_pct, c, c.morado, "drawdown (%)") : null),
    [d, c],
  );

  if (!hay) return <Aviso nivel="error">Este resultado no tiene estres.json.</Aviso>;
  if (datos.isError) {
    return (
      <Aviso nivel="error">
        {datos.error instanceof Error ? datos.error.message : String(datos.error)}
      </Aviso>
    );
  }
  if (!d) return <p>Cargando el estrés…</p>;

  const filas = [
    { nombre: "Neto", p: d.neto, unidad: "" },
    { nombre: "Drawdown máximo", p: d.dd, unidad: " %" },
    { nombre: "Sharpe", p: d.sharpe, unidad: "" },
  ];
  return (
    <>
      <Aviso nivel="advertencia" titulo="Prueba de estrés, no validación">
        {AVISO_ESTRES} Esto no cuenta como validación ni sustituye al holdout: enseña cómo se
        comportaría el EA en caminos que podrían pasar, no cuánto va a ganar.
      </Aviso>
      {d.disenada && (
        <Aviso nivel="error" titulo="Diseñada sobre el futuro simulado">
          Esta estrategia se optimizó sobre estos caminos simulados
          {diseno.data ? `: ${diseno.data.evaluadas} pruebas que suman a la N` : ""}. Tiene que
          pasar la validación completa con datos reales antes de creer nada de lo que se ve aquí.
        </Aviso>
      )}
      <div className="estres-resumen">
        <AnilloMetrica
          valor={d.prob_perdida_pct / 100}
          etiqueta="Caminos en pérdida"
          texto={`${numero(d.prob_perdida_pct, 1)} %`}
        />
        <dl className="estres-ficha">
          <div>
            <dt>Caminos</dt>
            <dd className="cifras">{d.caminos.toLocaleString("es-ES")}</dd>
          </div>
          <div>
            <dt>Horizonte</dt>
            <dd className="cifras">{d.horizonte_dias} días</dd>
          </div>
          <div>
            <dt>Modelo</dt>
            <dd>{d.modelo}</dd>
          </div>
          <div>
            <dt>Semilla</dt>
            <dd className="cifras">{d.semilla}</dd>
          </div>
          <div>
            <dt>Operaciones por camino (mediana)</dt>
            <dd className="cifras">{numero(d.operaciones_mediana, 0)}</dd>
          </div>
          <div>
            <dt>Simulación desde</dt>
            <dd className="cifras">{d.inicio.slice(0, 10)}</dd>
          </div>
        </dl>
      </div>
      <Panel titulo="Distribución de resultados">
        <Tabla columnas={COLUMNAS} filas={filas} />
        <p className="estres-nota">
          Los percentiles son de los {d.caminos.toLocaleString("es-ES")} caminos simulados. Un P95
          de drawdown es el de los peores caminos, no el peor posible.
        </p>
      </Panel>
      <div className="estres-rejilla">
        <Panel titulo="Banda de equity simulada">
          {equity && <Grafico opcion={equity} etiqueta="Banda de equity simulada" />}
          <p className="estres-nota">Bandas P5-P95 y P25-P75, con la mediana.</p>
        </Panel>
        <Panel titulo="Banda de precio simulada">
          {precio && <Grafico opcion={precio} etiqueta="Banda de precio simulada" />}
          <p className="estres-nota">
            El histórico real termina en el corte del holdout; lo que sigue es simulado.
          </p>
        </Panel>
        <Panel titulo="Neto por camino">
          {netos && <Grafico opcion={netos} etiqueta="Distribución del neto por camino" />}
        </Panel>
        <Panel titulo="Drawdown máximo por camino">
          {caidas && <Grafico opcion={caidas} etiqueta="Distribución del drawdown por camino" />}
        </Panel>
      </div>
      {d.disenada && diseno.data && (
        <Panel titulo="Valores elegidos sobre los caminos simulados">
          <Tabla
            columnas={[
              { clave: "v", titulo: "Parámetros", celda: (f) => JSON.stringify(f.valores) },
              {
                clave: "p",
                titulo: "Puntuación",
                numerica: true,
                celda: (f) => numero(f.puntuacion, 3),
              },
              { clave: "m", titulo: "Meseta", celda: (f) => f.meseta },
            ]}
            filas={diseno.data.top}
          />
        </Panel>
      )}
    </>
  );
}
