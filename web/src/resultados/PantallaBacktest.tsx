import { useCallback, useMemo, useState, type ReactNode } from "react";
import { Aviso, Panel, Pestanas, Tabla, type Columna } from "../diseno";
import {
  FILAS_POR_PAGINA,
  NOMBRE_DIA,
  ORDEN_DIAS,
  celdasMapa,
  curvaDrawdown,
  curvaEquity,
  escalares,
  etiqueta,
  hayOperaciones,
  histograma,
  iso,
  numero,
  pagina,
  porPeriodo,
  puntosMaeMfe,
  totalPaginas,
  type Metricas,
  type Operacion,
  type PuntoCurva,
} from "./BacktestDatos";
import {
  BacktestGrafico,
  ejeBase,
  tooltipBase,
  type PaletaGrafico,
} from "./BacktestGrafico";
import { BacktestVelas } from "./BacktestVelas";
import {
  tiene,
  useFichero,
  type Carpeta,
  type Tabla as TablaParquet,
} from "./datos";
import "./backtest.css";

const AVISO_SIN_DATOS = "Este resultado no trae el fichero";

function Tarjeta({
  titulo,
  valor,
  tono,
  nota,
}: {
  titulo: string;
  valor: string;
  tono?: "pos" | "neg";
  nota?: string;
}) {
  return (
    <div className="backtest-tarjeta">
      <div className="backtest-tarjeta-k">{titulo}</div>
      <div
        className={`backtest-tarjeta-v cifras${tono ? ` backtest-${tono}` : ""}`}
      >
        {valor}
      </div>
      {nota && <div className="backtest-tarjeta-nota">{nota}</div>}
    </div>
  );
}

function TablaClaveValor({
  titulo,
  grupo,
}: {
  titulo: string;
  grupo: Record<string, unknown>;
}) {
  const filas = escalares(grupo);
  return (
    <Panel titulo={titulo}>
      <dl className="backtest-kv">
        {filas.map(([k, v]) => (
          <div key={k}>
            <dt>{etiqueta(k)}</dt>
            <dd className="cifras">
              {typeof v === "number" ? numero(v, 4) : (v ?? "—")}
            </dd>
          </div>
        ))}
      </dl>
    </Panel>
  );
}

function Vacio({ children }: { children: ReactNode }) {
  return <p className="backtest-vacio">{children}</p>;
}

function tono(v: number | null | undefined): "pos" | "neg" | undefined {
  if (v === null || v === undefined || v === 0) return undefined;
  return v > 0 ? "pos" : "neg";
}

/* ---------- Resumen ---------- */

function Resumen({ m, carpeta }: { m: Metricas; carpeta: Carpeta }) {
  const r = m.rentabilidad;
  const g = m.riesgo;
  const q = m.ratios;
  const o = m.operaciones;
  const d = m.distribucion;
  const params = Object.entries(carpeta.manifiesto?.params ?? {});
  return (
    <div className="backtest-bloque">
      <div className="backtest-tarjetas">
        <Tarjeta
          titulo="Beneficio neto"
          valor={numero(r.beneficio_neto)}
          tono={tono(r.beneficio_neto)}
        />
        <Tarjeta
          titulo="Retorno total"
          valor={`${numero(r.retorno_total_pct)} %`}
        />
        <Tarjeta titulo="CAGR" valor={`${numero(r.cagr_pct)} %`} />
        <Tarjeta
          titulo="Drawdown máximo"
          valor={`${numero(g.max_dd_pct)} %`}
          tono="neg"
        />
        <Tarjeta
          titulo="Sharpe"
          valor={numero(q.sharpe)}
          nota={
            typeof q.sharpe_convencion === "string"
              ? q.sharpe_convencion
              : undefined
          }
        />
        <Tarjeta titulo="Sortino" valor={numero(q.sortino)} />
        <Tarjeta titulo="Profit factor" valor={numero(q.profit_factor)} />
        <Tarjeta titulo="Operaciones" valor={String(o.numero ?? 0)} />
        <Tarjeta titulo="Acierto" valor={`${numero(o.acierto_pct, 1)} %`} />
        <Tarjeta titulo="Expectativa (R)" valor={numero(o.expectativa_r, 3)} />
        <Tarjeta
          titulo="t de la expectativa (p)"
          valor={`${numero(d.t_expectativa)} (${numero(d.p_valor, 4)})`}
        />
        <Tarjeta
          titulo="Exposición"
          valor={`${numero(o.exposicion_pct, 1)} %`}
        />
      </div>
      <div className="backtest-rejilla-2">
        <TablaClaveValor titulo="Rentabilidad" grupo={r} />
        <TablaClaveValor titulo="Riesgo" grupo={g} />
        <TablaClaveValor titulo="Ratios" grupo={q} />
        <TablaClaveValor titulo="Operaciones" grupo={o} />
        <TablaClaveValor titulo="Estabilidad" grupo={m.estabilidad} />
        <TablaClaveValor titulo="Distribución" grupo={d} />
      </div>
      {params.length > 0 && (
        <Panel titulo="Parámetros de la estrategia">
          <dl className="backtest-kv">
            {params.map(([k, v]) => (
              <div key={k}>
                <dt>{k}</dt>
                <dd className="cifras">{String(v)}</dd>
              </div>
            ))}
          </dl>
        </Panel>
      )}
    </div>
  );
}

/* ---------- Curva de equity ---------- */

function CurvaEquity({ puntos }: { puntos: PuntoCurva[] }) {
  const equity = useMemo(() => curvaEquity(puntos), [puntos]);
  const dd = useMemo(() => curvaDrawdown(puntos), [puntos]);
  const opEquity = useCallback(
    (p: PaletaGrafico) => ({
      animation: false,
      grid: { left: 70, right: 24, top: 20, bottom: 40 },
      tooltip: { trigger: "axis", ...tooltipBase(p) },
      xAxis: { type: "time", ...ejeBase(p) },
      yAxis: { type: "value", scale: true, ...ejeBase(p) },
      dataZoom: [{ type: "inside" }],
      series: [
        {
          name: "Capital",
          type: "line",
          showSymbol: false,
          data: equity,
          lineStyle: { color: p.acento, width: 1.5 },
          itemStyle: { color: p.acento },
        },
      ],
    }),
    [equity],
  );
  const opDd = useCallback(
    (p: PaletaGrafico) => ({
      animation: false,
      grid: { left: 70, right: 24, top: 20, bottom: 40 },
      tooltip: { trigger: "axis", ...tooltipBase(p) },
      xAxis: { type: "time", ...ejeBase(p) },
      yAxis: { type: "value", max: 0, ...ejeBase(p) },
      dataZoom: [{ type: "inside" }],
      series: [
        {
          name: "Drawdown (%)",
          type: "line",
          showSymbol: false,
          data: dd,
          lineStyle: { color: p.error, width: 1 },
          areaStyle: { color: p.error, opacity: 0.25 },
          itemStyle: { color: p.error },
        },
      ],
    }),
    [dd],
  );
  if (!puntos.length) return <Vacio>La curva de capital está vacía.</Vacio>;
  return (
    <div className="backtest-bloque">
      <Panel titulo="Capital">
        <BacktestGrafico
          opcion={opEquity}
          etiqueta="Curva de capital"
          alto={340}
        />
      </Panel>
      <Panel titulo="Drawdown (%)">
        <BacktestGrafico
          opcion={opDd}
          etiqueta="Drawdown en porcentaje"
          alto={220}
        />
      </Panel>
    </div>
  );
}

/* ---------- Regímenes ---------- */

function Regimenes({ ops }: { ops: Operacion[] }) {
  const con = ops.filter((o) => o.regimen).length;
  if (!con) {
    return (
      <Vacio>
        Llega en la fase 5: el clasificador de regímenes aún no existe, así que
        el campo «régimen al entrar» de cada operación queda vacío.
      </Vacio>
    );
  }
  return (
    <Vacio>
      {con} operaciones traen régimen al entrar. El desglose por régimen llega
      en la fase 5.
    </Vacio>
  );
}

/* ---------- Operaciones ---------- */

function claseNeto(v: number | null): string {
  return v === null ? "" : v > 0 ? "backtest-pos" : v < 0 ? "backtest-neg" : "";
}

const COLUMNAS_OPS: Columna<Operacion>[] = [
  { clave: "entrada", titulo: "Entrada", celda: (o) => iso(o.entrada_ts) },
  { clave: "salida", titulo: "Salida", celda: (o) => iso(o.salida_ts) },
  { clave: "orden", titulo: "Orden", celda: (o) => o.orden },
  { clave: "dir", titulo: "Dir.", celda: (o) => (o.direccion > 0 ? "L" : "C") },
  {
    clave: "lotes",
    titulo: "Lotes",
    numerica: true,
    celda: (o) => numero(o.lotes),
  },
  {
    clave: "pe",
    titulo: "Precio entrada",
    numerica: true,
    celda: (o) => numero(o.precio_entrada, 5),
  },
  {
    clave: "ps",
    titulo: "Precio salida",
    numerica: true,
    celda: (o) => numero(o.precio_salida, 5),
  },
  { clave: "motivo", titulo: "Motivo", celda: (o) => o.motivo },
  {
    clave: "comision",
    titulo: "Comisión",
    numerica: true,
    celda: (o) => numero(o.comision),
  },
  {
    clave: "swap",
    titulo: "Swap",
    numerica: true,
    celda: (o) => numero(o.swap),
  },
  {
    clave: "neto",
    titulo: "Neto",
    numerica: true,
    celda: (o) => <span className={claseNeto(o.neto)}>{numero(o.neto)}</span>,
  },
  { clave: "r", titulo: "R", numerica: true, celda: (o) => numero(o.r) },
  {
    clave: "mae",
    titulo: "MAE",
    numerica: true,
    celda: (o) => numero(o.mae, 4),
  },
  {
    clave: "mfe",
    titulo: "MFE",
    numerica: true,
    celda: (o) => numero(o.mfe, 4),
  },
];

function Operaciones({ tabla }: { tabla: TablaParquet<Operacion> }) {
  const [n, setN] = useState(0);
  const paginas = totalPaginas(tabla.filas.length);
  return (
    <div className="backtest-bloque">
      <p className="backtest-nota">
        {tabla.total} operaciones
        {tabla.recortado
          ? ` (la API sirve las primeras ${tabla.filas.length}; todas están en operaciones.parquet)`
          : ""}
        .
      </p>
      <div className="backtest-tabla">
        <Tabla
          columnas={COLUMNAS_OPS}
          filas={pagina(tabla.filas, n)}
          vacio="El backtest no hizo ninguna operación."
        />
      </div>
      {paginas > 1 && (
        <div className="backtest-paginas">
          <button
            type="button"
            className="herramienta"
            disabled={n === 0}
            onClick={() => setN((x) => x - 1)}
          >
            ← Anteriores
          </button>
          <span className="cifras">
            {n * FILAS_POR_PAGINA + 1}–
            {Math.min(tabla.filas.length, (n + 1) * FILAS_POR_PAGINA)} de{" "}
            {tabla.filas.length}
          </span>
          <button
            type="button"
            className="herramienta"
            disabled={n >= paginas - 1}
            onClick={() => setN((x) => x + 1)}
          >
            Siguientes →
          </button>
        </div>
      )}
    </div>
  );
}

/* ---------- Análisis ---------- */

function Analisis({ m, ops }: { m: Metricas; ops: Operacion[] }) {
  const anios = useMemo(() => porPeriodo(m.rentabilidad.por_anio), [m]);
  const celdas = useMemo(() => celdasMapa(m.desgloses.mapa_dia_hora), [m]);
  const maxMapa = useMemo(
    () => Math.max(1, ...celdas.map((c) => Math.abs(c[2]))),
    [celdas],
  );
  const puntos = useMemo(() => puntosMaeMfe(ops), [ops]);
  const dias = useMemo(
    () =>
      Object.entries(m.desgloses.por_dia_semana ?? {}).map(
        ([d, v]) =>
          [NOMBRE_DIA[d as keyof typeof NOMBRE_DIA] ?? d, v] as [
            string,
            number,
          ],
      ),
    [m],
  );
  const horas = useMemo(
    () => Object.entries(m.desgloses.por_hora_broker ?? {}),
    [m],
  );

  const barras = useCallback(
    (datos: [string, number][], nombre: string) => (p: PaletaGrafico) => ({
      animation: false,
      grid: { left: 60, right: 20, top: 16, bottom: 36 },
      tooltip: { trigger: "axis", ...tooltipBase(p) },
      xAxis: { type: "category", data: datos.map((d) => d[0]), ...ejeBase(p) },
      yAxis: { type: "value", ...ejeBase(p) },
      series: [
        {
          name: nombre,
          type: "bar",
          data: datos.map((d) => ({
            value: d[1],
            itemStyle: { color: d[1] >= 0 ? p.ok : p.error },
          })),
        },
      ],
    }),
    [],
  );
  const opAnio = useMemo(() => barras(anios, "Neto por año"), [barras, anios]);
  const opDia = useMemo(
    () => barras(dias, "Neto por día de la semana"),
    [barras, dias],
  );
  const opHora = useMemo(
    () => barras(horas, "Neto por hora del bróker"),
    [barras, horas],
  );
  const opMapa = useCallback(
    (p: PaletaGrafico) => ({
      animation: false,
      grid: { left: 90, right: 20, top: 16, bottom: 84 },
      tooltip: {
        position: "top",
        ...tooltipBase(p),
        formatter: (x: { value: [number, number, number] }) =>
          `${ORDEN_DIAS[x.value[1]] ?? ""} ${String(x.value[0]).padStart(2, "0")} h: ${numero(x.value[2])}`,
      },
      xAxis: {
        type: "category",
        data: Array.from({ length: 24 }, (_, h) => String(h).padStart(2, "0")),
        splitArea: { show: false },
        ...ejeBase(p),
      },
      yAxis: {
        type: "category",
        data: ORDEN_DIAS,
        inverse: true,
        ...ejeBase(p),
      },
      visualMap: {
        min: -maxMapa,
        max: maxMapa,
        calculable: true,
        orient: "horizontal",
        left: "center",
        bottom: 0,
        inRange: { color: [p.error, p.panel2, p.ok] },
        textStyle: { color: p.suave },
      },
      series: [
        {
          type: "heatmap",
          data: celdas,
          itemStyle: { borderColor: p.fondo, borderWidth: 1 },
        },
      ],
    }),
    [celdas, maxMapa],
  );
  const opMae = useCallback(
    (p: PaletaGrafico) => ({
      animation: false,
      grid: { left: 70, right: 20, top: 16, bottom: 44 },
      tooltip: { trigger: "item", ...tooltipBase(p) },
      xAxis: {
        type: "value",
        name: "MAE",
        nameLocation: "middle",
        nameGap: 26,
        ...ejeBase(p),
      },
      yAxis: { type: "value", name: "MFE", ...ejeBase(p) },
      series: [
        {
          type: "scatter",
          symbolSize: 6,
          data: puntos.map((x) => ({
            value: [x.mae, x.mfe],
            itemStyle: { color: x.gana ? p.ok : p.error, opacity: 0.7 },
          })),
        },
      ],
    }),
    [puntos],
  );
  if (!ops.length)
    return <Vacio>Sin operaciones no hay nada que analizar.</Vacio>;
  const dir = Object.entries(m.desgloses.por_direccion ?? {});
  const mm = m.mae_mfe;
  return (
    <div className="backtest-bloque">
      <Panel titulo="Beneficio por año">
        {anios.length ? (
          <BacktestGrafico opcion={opAnio} etiqueta="Neto por año" alto={240} />
        ) : (
          <Vacio>Sin datos por año.</Vacio>
        )}
      </Panel>
      <div className="backtest-rejilla-2">
        <Panel titulo="Neto por día de la semana (entrada)">
          <BacktestGrafico
            opcion={opDia}
            etiqueta="Neto por día de la semana"
            alto={220}
          />
        </Panel>
        <Panel titulo="Neto por hora del bróker (entrada)">
          <BacktestGrafico
            opcion={opHora}
            etiqueta="Neto por hora del bróker"
            alto={220}
          />
        </Panel>
      </div>
      <Panel titulo="Mapa de calor: día de la semana × hora del bróker (neto)">
        <BacktestGrafico
          opcion={opMapa}
          etiqueta="Mapa de calor del neto por día y hora"
          alto={340}
        />
      </Panel>
      <Panel titulo="MAE frente a MFE (verde: ganadoras)">
        <BacktestGrafico
          opcion={opMae}
          etiqueta="Dispersión de MAE frente a MFE"
          alto={320}
        />
      </Panel>
      <div className="backtest-rejilla-2">
        <Panel titulo="Por dirección">
          <dl className="backtest-kv">
            {dir.map(([k, v]) => (
              <div key={k}>
                <dt>{k}</dt>
                <dd className="cifras">
                  {v.numero} operaciones · neto {numero(v.neto)}
                </dd>
              </div>
            ))}
          </dl>
        </Panel>
        <Panel titulo="MAE y MFE">
          <dl className="backtest-kv">
            {Object.entries(mm.mae_percentiles ?? {}).map(([k, v]) => (
              <div key={`mae-${k}`}>
                <dt>MAE {k}</dt>
                <dd className="cifras">{numero(v, 4)}</dd>
              </div>
            ))}
            {Object.entries(mm.mfe_percentiles ?? {}).map(([k, v]) => (
              <div key={`mfe-${k}`}>
                <dt>MFE {k}</dt>
                <dd className="cifras">{numero(v, 4)}</dd>
              </div>
            ))}
            <div>
              <dt>suma MFE / suma MAE</dt>
              <dd className="cifras">
                {numero(mm.suma_mfe_entre_suma_mae, 4)}
              </dd>
            </div>
            <div>
              <dt>eficiencia MFE</dt>
              <dd className="cifras">{numero(mm.eficiencia_mfe_pct, 2)} %</dd>
            </div>
          </dl>
        </Panel>
      </div>
    </div>
  );
}

/* ---------- Riesgo ---------- */

function Riesgo({ m, ops }: { m: Metricas; ops: Operacion[] }) {
  const g = m.riesgo;
  const d = m.distribucion;
  const columnas = useMemo(() => histograma(ops.map((o) => o.neto)), [ops]);
  const opHist = useCallback(
    (p: PaletaGrafico) => ({
      animation: false,
      grid: { left: 60, right: 20, top: 16, bottom: 40 },
      tooltip: {
        trigger: "axis",
        ...tooltipBase(p),
        formatter: (x: { dataIndex: number }[]) => {
          const c = columnas[x[0]?.dataIndex ?? 0];
          return c
            ? `${numero(c.desde)} a ${numero(c.hasta)}: ${c.n} operaciones`
            : "";
        },
      },
      xAxis: {
        type: "category",
        data: columnas.map((c) => numero((c.desde + c.hasta) / 2, 0)),
        ...ejeBase(p),
      },
      yAxis: { type: "value", name: "operaciones", ...ejeBase(p) },
      series: [
        {
          type: "bar",
          barCategoryGap: "5%",
          data: columnas.map((c) => ({
            value: c.n,
            itemStyle: { color: (c.desde + c.hasta) / 2 >= 0 ? p.ok : p.error },
          })),
        },
      ],
    }),
    [columnas],
  );
  return (
    <div className="backtest-bloque">
      <div className="backtest-tarjetas">
        <Tarjeta
          titulo="VaR 95 % diario"
          valor={`${numero(g.var_95_diario_pct, 3)} %`}
        />
        <Tarjeta
          titulo="CVaR 95 % diario"
          valor={`${numero(g.cvar_95_diario_pct, 3)} %`}
        />
        <Tarjeta
          titulo="Peor día"
          valor={`${numero(g.peor_dia_pct, 3)} %`}
          tono="neg"
        />
        <Tarjeta
          titulo="Peor mes"
          valor={numero(g.peor_mes_dinero)}
          tono="neg"
        />
        <Tarjeta
          titulo="Drawdown máximo"
          valor={`${numero(g.max_dd_pct)} %`}
          tono="neg"
        />
        <Tarjeta
          titulo="Duración del peor drawdown"
          valor={`${numero(g.duracion_peor_dd_dias, 0)} días`}
        />
        <Tarjeta
          titulo="Volatilidad anual"
          valor={`${numero(g.volatilidad_anual_pct)} %`}
        />
        <Tarjeta titulo="Ulcer index" valor={numero(g.ulcer_index)} />
        <Tarjeta
          titulo="Exceso de curtosis"
          valor={numero(d.curtosis_exceso)}
        />
        <Tarjeta
          titulo="Curtosis robusta (Moors)"
          valor={numero(d.curtosis_robusta_moors)}
        />
        <Tarjeta titulo="Asimetría" valor={numero(d.asimetria)} />
        <Tarjeta
          titulo="P1 de las operaciones"
          valor={numero(d.p1_operaciones)}
          tono="neg"
        />
      </div>
      <Panel titulo="Distribución del neto por operación">
        {columnas.length ? (
          <BacktestGrafico
            opcion={opHist}
            etiqueta="Histograma del neto por operación"
            alto={280}
          />
        ) : (
          <Vacio>Sin operaciones.</Vacio>
        )}
      </Panel>
    </div>
  );
}

/* ---------- Montecarlo ---------- */

function Montecarlo() {
  return (
    <Vacio>
      El backtest no calcula Monte Carlo: sus familias salen de la suite de
      validación. Lanza una validación de esta estrategia y las verás en su
      pantalla.
    </Vacio>
  );
}

/* ---------- Pantalla ---------- */

function Cargando({ children }: { children: ReactNode }) {
  return <p className="backtest-vacio">{children}</p>;
}

export function PantallaBacktest({ carpeta }: { carpeta: Carpeta }) {
  const c = carpeta.carpeta;
  const hayM = tiene(carpeta, "metricas.json");
  const hayO = tiene(carpeta, "operaciones.parquet");
  const hayR = tiene(carpeta, "retornos.parquet");
  const metricas = useFichero<Metricas>(c, "metricas.json", hayM);
  const operaciones = useFichero<TablaParquet<Operacion>>(
    c,
    "operaciones.parquet",
    hayO,
  );
  const retornos = useFichero<TablaParquet<PuntoCurva>>(
    c,
    "retornos.parquet",
    hayR,
  );

  const m = metricas.data;
  const ops = useMemo(() => operaciones.data?.filas ?? [], [operaciones.data]);
  const puntos = useMemo(() => retornos.data?.filas ?? [], [retornos.data]);

  const falta = (nombre: string, hay: boolean) =>
    hay ? null : (
      <Vacio>
        {AVISO_SIN_DATOS} {nombre}.
      </Vacio>
    );
  const error = [metricas, operaciones, retornos].find((q) => q.isError);

  const pestanas = [
    {
      id: "resumen",
      titulo: "Resumen",
      contenido: m ? (
        <Resumen m={m} carpeta={carpeta} />
      ) : (
        (falta("metricas.json", hayM) ?? <Cargando>Cargando…</Cargando>)
      ),
    },
    {
      id: "equity",
      titulo: "Curva de equity",
      contenido: hayR ? (
        retornos.data ? (
          <CurvaEquity puntos={puntos} />
        ) : (
          <Cargando>Cargando…</Cargando>
        )
      ) : (
        falta("retornos.parquet", hayR)
      ),
    },
    {
      id: "regimenes",
      titulo: "Regímenes",
      contenido: hayO ? (
        operaciones.data ? (
          <Regimenes ops={ops} />
        ) : (
          <Cargando>Cargando…</Cargando>
        )
      ) : (
        falta("operaciones.parquet", hayO)
      ),
    },
    {
      id: "operaciones",
      titulo: "Operaciones",
      contenido: hayO ? (
        operaciones.data ? (
          <Operaciones tabla={operaciones.data} />
        ) : (
          <Cargando>Cargando…</Cargando>
        )
      ) : (
        falta("operaciones.parquet", hayO)
      ),
    },
    {
      id: "analisis",
      titulo: "Análisis",
      contenido:
        m && operaciones.data ? (
          <Analisis m={m} ops={ops} />
        ) : (
          (falta("metricas.json u operaciones.parquet", hayM && hayO) ?? (
            <Cargando>Cargando…</Cargando>
          ))
        ),
    },
    {
      id: "riesgo",
      titulo: "Riesgo",
      contenido:
        m && operaciones.data ? (
          <Riesgo m={m} ops={ops} />
        ) : (
          (falta("metricas.json u operaciones.parquet", hayM && hayO) ?? (
            <Cargando>Cargando…</Cargando>
          ))
        ),
    },
    { id: "montecarlo", titulo: "Montecarlo", contenido: <Montecarlo /> },
    {
      id: "velas",
      titulo: "Velas",
      contenido: carpeta.manifiesto ? (
        <BacktestVelas carpeta={c} ops={ops} />
      ) : (
        <Vacio>Sin manifiesto no se sabe qué velas dibujar.</Vacio>
      ),
    },
  ];

  return (
    <>
      {error && (
        <Aviso nivel="error">
          {error.error instanceof Error
            ? error.error.message
            : String(error.error)}
        </Aviso>
      )}
      {m && !hayOperaciones(m) && (
        <Aviso nivel="info">Este backtest no hizo ninguna operación.</Aviso>
      )}
      <Pestanas pestanas={pestanas} />
    </>
  );
}
