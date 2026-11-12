import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  CandlestickSeries,
  ColorType,
  createChart,
  createSeriesMarkers,
  LineSeries,
  LineStyle,
  type IChartApi,
  type ISeriesApi,
  type ISeriesMarkersPluginApi,
  type SeriesMarker,
  type Time,
  type UTCTimestamp,
} from "lightweight-charts";
import { useEffect, useMemo, useRef, useState } from "react";
import { Aviso, Panel } from "../diseno";
import { gestion } from "../gestion/api";
import { Navegacion, Pie } from "../gestion/Navegacion";
import "../gestion/gestion.css";
import { api } from "../lienzo/api";
import { TIMEFRAMES, type Grafo } from "../lienzo/modelo";
import { leerPaleta, useTemaDocumento } from "../resultados/BacktestGrafico";
import {
  abiertas,
  apiReplay,
  avanzar,
  cerradas,
  distancia,
  indiceDe,
  isoDe,
  ordenesHasta,
  puntosProyeccion,
  puedeCerrar,
  VELOCIDADES,
  type Accion,
  type OperacionReplay,
  type OrdenManual,
  type VelasReplay,
} from "./replay";
import "./replay.css";

interface Ajuste {
  simbolo: string;
  tf: string;
  desde: string;
  estrategia: string; // "id:version", o "" sin indicadores
}

const COLORES_LINEA = [
  "#5b8def",
  "#e6a23c",
  "#a07ce6",
  "#3cb4b4",
  "#e66c9c",
  "#8fbf4d",
];

function cifra(x: number | null | undefined, d = 2): string {
  return x === null || x === undefined || !Number.isFinite(x)
    ? "—"
    : x.toFixed(d);
}

function fecha(t: number): string {
  return new Date(t * 1000).toISOString().slice(0, 16).replace("T", " ");
}

/** El gráfico del replay: las velas hasta la posición, las líneas del grafo y las operaciones. */
function GraficoReplay({
  v,
  pos,
  ops,
}: {
  v: VelasReplay;
  pos: number;
  ops: OperacionReplay[];
}) {
  const caja = useRef<HTMLDivElement>(null);
  const g = useRef<IChartApi | null>(null);
  const velas = useRef<ISeriesApi<"Candlestick"> | null>(null);
  const lineas = useRef<ISeriesApi<"Line">[]>([]);
  const proyeccion = useRef<ISeriesApi<"Line"> | null>(null);
  const marcas = useRef<ISeriesMarkersPluginApi<Time> | null>(null);
  const dibujado = useRef(-1);
  const tema = useTemaDocumento();

  useEffect(() => {
    if (!caja.current) return;
    const grafico = createChart(caja.current, {
      autoSize: true,
      timeScale: { timeVisible: true, secondsVisible: false, rightOffset: 8 },
      rightPriceScale: { borderVisible: false },
      localization: { locale: "es-ES" },
    });
    velas.current = grafico.addSeries(CandlestickSeries, {
      borderVisible: false,
    });
    marcas.current = createSeriesMarkers(velas.current, []);
    let color = 0;
    lineas.current = v.lineas.map((l) =>
      grafico.addSeries(
        LineSeries,
        {
          color: COLORES_LINEA[color++ % COLORES_LINEA.length],
          lineWidth: 1,
          priceLineVisible: false,
          lastValueVisible: false,
          title: l.id,
        },
        l.precio ? 0 : 1,
      ),
    );
    // Las «velas del futuro» de Pattern Scalp: discontinuas, como proyección, nunca como velas.
    proyeccion.current = v.proyeccion
      ? grafico.addSeries(LineSeries, {
          color: "#9a8cff",
          lineWidth: 2,
          lineStyle: LineStyle.Dashed,
          priceLineVisible: false,
          lastValueVisible: false,
          title: "proyección",
        })
      : null;
    g.current = grafico;
    dibujado.current = -1;
    return () => {
      grafico.remove();
      g.current = null;
      velas.current = null;
      marcas.current = null;
      lineas.current = [];
      proyeccion.current = null;
    };
  }, [v]);

  useEffect(() => {
    const p = leerPaleta();
    g.current?.applyOptions({
      layout: {
        background: { type: ColorType.Solid, color: p.fondo },
        textColor: p.suave,
      },
      grid: { vertLines: { color: p.panel2 }, horzLines: { color: p.panel2 } },
      timeScale: { borderColor: p.borde },
    });
    velas.current?.applyOptions({
      upColor: p.ok,
      downColor: p.error,
      wickUpColor: p.ok,
      wickDownColor: p.error,
    });
  }, [tema, v]);

  useEffect(() => {
    const s = velas.current;
    if (!s) return;
    const vela = (i: number) => ({
      time: v.t[i] as UTCTimestamp,
      open: v.o[i] as number,
      high: v.h[i] as number,
      low: v.l[i] as number,
      close: v.c[i] as number,
    });
    const punto = (l: VelasReplay["lineas"][number], i: number) => {
      const x = l.valores[i];
      return x === null || x === undefined
        ? { time: v.t[i] as UTCTimestamp }
        : { time: v.t[i] as UTCTimestamp, value: x };
    };
    if (pos === dibujado.current + 1 && pos > 0) {
      s.update(vela(pos)); // un paso: solo la vela nueva
      v.lineas.forEach((l, k) => lineas.current[k]?.update(punto(l, pos)));
    } else {
      const idx = Array.from({ length: pos + 1 }, (_, i) => i);
      s.setData(idx.map(vela));
      v.lineas.forEach((l, k) =>
        lineas.current[k]?.setData(idx.map((i) => punto(l, i))),
      );
      g.current?.timeScale().scrollToRealTime();
    }
    dibujado.current = pos;
    proyeccion.current?.setData(
      puntosProyeccion(v, pos).map((q) => ({ time: q.time as UTCTimestamp, value: q.value })),
    );
  }, [v, pos]);

  useEffect(() => {
    const p = leerPaleta();
    const ahora = v.t[pos] ?? 0;
    const m: SeriesMarker<Time>[] = [];
    for (const o of ops) {
      const largo = o.direccion > 0;
      if (o.entrada_t <= ahora)
        m.push({
          time: o.entrada_t as UTCTimestamp,
          position: largo ? "belowBar" : "aboveBar",
          shape: largo ? "arrowUp" : "arrowDown",
          color: largo ? p.azul : p.acento,
        });
      if (o.motivo !== "fin_datos" && o.salida_t <= ahora)
        m.push({
          time: o.salida_t as UTCTimestamp,
          position: largo ? "aboveBar" : "belowBar",
          shape: "circle",
          color: o.neto > 0 ? p.ok : p.error,
        });
    }
    m.sort((a, b) => (a.time as number) - (b.time as number));
    marcas.current?.setMarkers(m);
  }, [v, ops, pos, tema]);

  return (
    <div className="replay-grafico" ref={caja} aria-label="Velas del replay" />
  );
}

/** `/replay`: las velas una a una con los indicadores de un grafo, órdenes manuales y sus
 * métricas con el mismo motor que un backtest. Solo datos anteriores al corte del holdout. */
export function PaginaReplay() {
  const cliente = useQueryClient();
  const simbolos = useQuery({ queryKey: ["simbolos"], queryFn: api.simbolos });
  const proyectos = useQuery({
    queryKey: ["resumen-proyectos"],
    queryFn: gestion.resumen,
  });
  const sesiones = useQuery({
    queryKey: ["replay-sesiones"],
    queryFn: apiReplay.sesiones,
  });
  const [aj, setAj] = useState<Ajuste>({
    simbolo: "",
    tf: "H1",
    desde: "",
    estrategia: "",
  });
  const [v, setV] = useState<VelasReplay | null>(null);
  const [cargando, setCargando] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [pos, setPos] = useState(0);
  const [play, setPlay] = useState(false);
  const [velocidad, setVelocidad] = useState<number>(2);
  const [ordenes, setOrdenes] = useState<OrdenManual[]>([]);
  const [lotes, setLotes] = useState("0.01");
  const [stop, setStop] = useState("");
  const [objetivo, setObjetivo] = useState("");
  const [salto, setSalto] = useState("");
  const [nombre, setNombre] = useState("replay");
  const [sesionId, setSesionId] = useState<string | null>(null);
  const [guardado, setGuardado] = useState<string | null>(null);
  // En play, las métricas se piden una vez por segundo, no en cada vela.
  const [consultaPlay, setConsultaPlay] = useState(0);
  const posRef = useRef(pos);
  useEffect(() => {
    posRef.current = pos;
  }, [pos]);

  const conFicha = (simbolos.data ?? []).filter((s) => s.ficha);
  const estrategias = (proyectos.data ?? []).flatMap((p) =>
    p.estrategias
      .filter((e) => e.ultima_version)
      .map((e) => ({
        clave: `${e.id}:${e.ultima_version?.numero}`,
        nombre: `${p.nombre} / ${e.nombre}`,
      })),
  );

  // El play: avanza solo, a `velocidad` velas por segundo, hasta la última.
  useEffect(() => {
    if (!play || !v) return;
    const id = window.setInterval(() => {
      setPos((p) => {
        const n = avanzar(p, 1, v.t.length);
        if (n === p) setPlay(false);
        return n;
      });
    }, 1000 / velocidad);
    return () => window.clearInterval(id);
  }, [play, velocidad, v]);

  useEffect(() => {
    if (!play) return;
    const id = window.setInterval(() => setConsultaPlay(posRef.current), 1000);
    return () => window.clearInterval(id);
  }, [play]);
  const consulta = play ? consultaPlay : pos;

  const hasta = v ? v.t[Math.min(consulta, v.t.length - 1)] : undefined;
  const sesion = useQuery({
    queryKey: ["replay-sesion", aj.simbolo, aj.tf, v?.t[0], hasta, ordenes],
    queryFn: () =>
      apiReplay.sesion({
        simbolo: aj.simbolo,
        tf: aj.tf,
        desde: isoDe(v?.t[0] as number),
        hasta: isoDe(hasta as number),
        ordenes,
      }),
    enabled: v !== null && hasta !== undefined,
    placeholderData: (previo) => previo,
  });

  async function empezar(
    a: Ajuste,
    ordenesIniciales: OrdenManual[] = [],
    posicion: string | null = null,
  ) {
    setError(null);
    setCargando(true);
    setPlay(false);
    try {
      let grafo: Grafo | null = null;
      if (a.estrategia) {
        const [id, numero] = a.estrategia.split(":").map(Number);
        grafo = await api.version(id as number, numero as number);
      }
      const datos = await apiReplay.velas({
        simbolo: a.simbolo,
        tf: a.tf,
        desde: a.desde
          ? new Date(a.desde).toISOString()
          : "1970-01-01T00:00:00Z",
        grafo,
      });
      setV(datos);
      setOrdenes(ordenesIniciales);
      const i = posicion ? indiceDe(datos.t, posicion) : 0;
      setPos(Math.max(0, i));
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setCargando(false);
    }
  }

  async function abrirSesion(id: string) {
    const s = await apiReplay.leer(id);
    // Con las líneas de la estrategia con que se guardó, si sigue existiendo.
    const estrategia =
      s.estrategia && estrategias.some((e) => e.clave === s.estrategia)
        ? s.estrategia
        : "";
    const nuevo = {
      simbolo: s.simbolo,
      tf: s.tf,
      desde: s.desde.slice(0, 10),
      estrategia,
    };
    setAj(nuevo);
    setNombre(s.nombre);
    setSesionId(id);
    await empezar(nuevo, s.ordenes, s.posicion);
  }

  async function guardar() {
    if (!v) return;
    const r = await apiReplay.guardar(
      {
        nombre,
        simbolo: aj.simbolo,
        tf: aj.tf,
        desde: isoDe(v.t[0] as number),
        hasta: isoDe(v.t[pos] as number),
        posicion: isoDe(v.t[pos] as number),
        ordenes,
        estrategia: aj.estrategia || null,
      },
      sesionId,
    );
    setSesionId(r.id);
    setGuardado(new Date().toLocaleTimeString("es-ES"));
    void cliente.invalidateQueries({ queryKey: ["replay-sesiones"] });
  }

  const ahora = v ? isoDe(v.t[pos] as number) : "";
  const vivas = abiertas(sesion.data);
  const hechas = cerradas(sesion.data);
  const pendientes = ordenes.filter((o) => o.ts === ahora);

  function ordenar(accion: Accion) {
    if (!v) return;
    setOrdenes((os) => [
      ...os,
      {
        ts: ahora,
        accion,
        lotes: Math.max(0.01, Number(lotes.replace(",", ".")) || 0.01),
        stop: accion === "cerrar" ? null : distancia(stop, v.punto),
        objetivo: accion === "cerrar" ? null : distancia(objetivo, v.punto),
      },
    ]);
  }

  const ultima = v ? v.t.length - 1 : 0;
  const metricas = sesion.data?.metricas;
  const flotante = useMemo(
    () => vivas.reduce((a, o) => a + o.neto, 0),
    [vivas],
  );

  return (
    <div className="gestion replay-pagina">
      <Navegacion titulo="Replay" />
      <Panel titulo="Tramo">
        <div className="gestion-fila">
          <label className="gestion-campo">
            <span>Símbolo</span>
            <select
              className="prop-campo"
              value={aj.simbolo}
              onChange={(e) => setAj({ ...aj, simbolo: e.target.value })}
            >
              <option value="">Elige un símbolo</option>
              {conFicha.map((s) => (
                <option key={s.simbolo} value={s.simbolo}>
                  {s.simbolo}
                </option>
              ))}
            </select>
          </label>
          <label className="gestion-campo">
            <span>Timeframe</span>
            <select
              className="prop-campo replay-corto"
              value={aj.tf}
              onChange={(e) => setAj({ ...aj, tf: e.target.value })}
            >
              {TIMEFRAMES.map((t) => (
                <option key={t}>{t}</option>
              ))}
            </select>
          </label>
          <label className="gestion-campo">
            <span>Desde</span>
            <input
              className="prop-campo replay-corto"
              type="date"
              value={aj.desde}
              onChange={(e) => setAj({ ...aj, desde: e.target.value })}
            />
          </label>
          <label className="gestion-campo">
            <span>Indicadores de</span>
            <select
              className="prop-campo"
              value={aj.estrategia}
              onChange={(e) => setAj({ ...aj, estrategia: e.target.value })}
            >
              <option value="">Sin indicadores</option>
              {estrategias.map((e) => (
                <option key={e.clave} value={e.clave}>
                  {e.nombre}
                </option>
              ))}
            </select>
          </label>
          <button
            type="button"
            className="herramienta herramienta-principal"
            disabled={!aj.simbolo || cargando}
            onClick={() => {
              setSesionId(null);
              void empezar(aj);
            }}
          >
            {cargando ? "Cargando…" : "Empezar"}
          </button>
          {(sesiones.data ?? []).length > 0 && (
            <label className="gestion-campo">
              <span>Sesiones guardadas</span>
              <select
                className="prop-campo"
                value={sesionId ?? ""}
                onChange={(e) =>
                  e.target.value && void abrirSesion(e.target.value)
                }
              >
                <option value="">Abrir una sesión</option>
                {(sesiones.data ?? []).map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.nombre} · {s.simbolo} {s.tf} · {s.ordenes} órdenes
                  </option>
                ))}
              </select>
            </label>
          )}
        </div>
        {error && (
          <Aviso nivel="error" titulo="No se pudo empezar">
            {error}
          </Aviso>
        )}
      </Panel>

      {v && (
        <>
          <div className="replay-cuerpo">
            <Panel
              titulo={`${aj.simbolo} ${aj.tf} · ${fecha(v.t[pos] as number)}`}
              acciones={
                <span className="gestion-suave">
                  Vela {pos + 1} de {v.t.length} · el holdout empieza el{" "}
                  {v.corte_holdout.slice(0, 10)} y no se enseña
                </span>
              }
            >
              <GraficoReplay
                v={v}
                pos={pos}
                ops={sesion.data?.operaciones ?? []}
              />
              <div
                className="replay-controles"
                role="toolbar"
                aria-label="Avance del replay"
              >
                <button
                  type="button"
                  className="herramienta"
                  onClick={() => {
                    // Rebobinar borra lo decidido después: no se puede operar con lo ya visto.
                    setOrdenes((os) => ordenesHasta(os, v.t[0] as number));
                    setPos(0);
                  }}
                >
                  Al inicio
                </button>
                <button
                  type="button"
                  className="herramienta herramienta-principal"
                  disabled={pos >= ultima}
                  onClick={() => {
                    setConsultaPlay(pos);
                    setPlay(!play);
                  }}
                >
                  {play ? "Pausa" : "Play"}
                </button>
                <button
                  type="button"
                  className="herramienta"
                  disabled={pos >= ultima}
                  onClick={() => setPos(avanzar(pos, 1, v.t.length))}
                >
                  +1 vela
                </button>
                <button
                  type="button"
                  className="herramienta"
                  disabled={pos >= ultima}
                  onClick={() => setPos(avanzar(pos, 10, v.t.length))}
                >
                  +10
                </button>
                <label className="replay-control">
                  Velocidad
                  <select
                    className="prop-campo replay-corto"
                    value={velocidad}
                    onChange={(e) => setVelocidad(Number(e.target.value))}
                  >
                    {VELOCIDADES.map((x) => (
                      <option key={x} value={x}>
                        {x} velas/s
                      </option>
                    ))}
                  </select>
                </label>
                <label className="replay-control">
                  Saltar a
                  <input
                    className="prop-campo replay-corto"
                    type="date"
                    value={salto}
                    onChange={(e) => setSalto(e.target.value)}
                  />
                </label>
                <button
                  type="button"
                  className="herramienta"
                  disabled={!salto}
                  onClick={() => {
                    const i = indiceDe(v.t, new Date(salto).toISOString());
                    // Solo hacia delante: las órdenes ya puestas no se reescriben.
                    setPos(i < 0 ? ultima : Math.max(pos, i));
                  }}
                >
                  Ir
                </button>
              </div>
              {pos >= ultima && (
                <p className="gestion-suave">
                  {v.fin_de_datos
                    ? "Última vela antes del corte del holdout."
                    : "Última vela de este tramo: empieza otro más adelante para seguir."}
                </p>
              )}
            </Panel>

            <Panel titulo="Órdenes">
              <p className="gestion-suave">
                Se deciden al cierre de esta vela y se ejecutan en la apertura
                de la siguiente, con los costes del activo.
              </p>
              <label className="gestion-campo">
                <span>Lotes</span>
                <input
                  className="prop-campo"
                  inputMode="decimal"
                  value={lotes}
                  onChange={(e) => setLotes(e.target.value)}
                />
              </label>
              <label className="gestion-campo">
                <span>Stop (puntos, opcional)</span>
                <input
                  className="prop-campo"
                  inputMode="decimal"
                  value={stop}
                  onChange={(e) => setStop(e.target.value)}
                />
              </label>
              <label className="gestion-campo">
                <span>Objetivo (puntos, opcional)</span>
                <input
                  className="prop-campo"
                  inputMode="decimal"
                  value={objetivo}
                  onChange={(e) => setObjetivo(e.target.value)}
                />
              </label>
              <div className="replay-ordenes">
                <button
                  type="button"
                  className="herramienta replay-compra"
                  disabled={pos >= ultima}
                  onClick={() => ordenar("compra")}
                >
                  Comprar
                </button>
                <button
                  type="button"
                  className="herramienta replay-venta"
                  disabled={pos >= ultima}
                  onClick={() => ordenar("venta")}
                >
                  Vender
                </button>
                <button
                  type="button"
                  className="herramienta"
                  disabled={
                    pos >= ultima || !puedeCerrar(ordenes, vivas.length, ahora)
                  }
                  onClick={() => ordenar("cerrar")}
                >
                  Cerrar todo
                </button>
              </div>
              {pendientes.length > 0 && (
                <ul className="replay-lista">
                  {pendientes.map((o, i) => (
                    <li key={i}>
                      {o.accion} {o.accion !== "cerrar" && `${o.lotes} lotes`} ·
                      en la apertura siguiente
                    </li>
                  ))}
                </ul>
              )}
              <h4 className="gestion-subtitulo">Abiertas</h4>
              {vivas.length === 0 ? (
                <p className="gestion-suave">Ninguna.</p>
              ) : (
                <ul className="replay-lista">
                  {vivas.map((o, i) => (
                    <li key={i}>
                      {o.direccion > 0 ? "Compra" : "Venta"} {o.lotes} a{" "}
                      {cifra(o.precio_entrada, 5)} · {cifra(o.neto)}
                    </li>
                  ))}
                </ul>
              )}
              <div className="gestion-fila replay-guardar">
                <input
                  className="prop-campo"
                  aria-label="Nombre de la sesión"
                  value={nombre}
                  onChange={(e) => setNombre(e.target.value)}
                />
                <button
                  type="button"
                  className="herramienta"
                  onClick={() => void guardar()}
                >
                  Guardar sesión
                </button>
                {guardado && (
                  <span className="gestion-suave">
                    Guardada a las {guardado}
                  </span>
                )}
              </div>
            </Panel>
          </div>

          <Panel titulo="Sesión">
            {sesion.error && (
              <Aviso nivel="error">{(sesion.error as Error).message}</Aviso>
            )}
            <dl className="replay-metricas">
              <div>
                <dt>Operaciones cerradas</dt>
                <dd>{hechas.length}</dd>
              </div>
              <div>
                <dt>Neto cerrado</dt>
                <dd>{cifra(hechas.reduce((a, o) => a + o.neto, 0))}</dd>
              </div>
              <div>
                <dt>Flotante</dt>
                <dd>{cifra(flotante)}</dd>
              </div>
              <div>
                <dt>Profit factor</dt>
                <dd>{cifra(metricas?.pf)}</dd>
              </div>
              <div>
                <dt>Máx. drawdown</dt>
                <dd>
                  {metricas?.max_dd_pct == null
                    ? "—"
                    : `${cifra(metricas.max_dd_pct)} %`}
                </dd>
              </div>
              <div>
                <dt>SQN</dt>
                <dd>{cifra(metricas?.sqn)}</dd>
              </div>
            </dl>
            <p className="gestion-suave">
              Las métricas cuentan lo abierto como cerrado en esta vela (como el
              final de un backtest). Mismo motor y mismas fichas de costes que
              un backtest.
            </p>
            {hechas.length > 0 && (
              <table className="replay-tabla">
                <thead>
                  <tr>
                    <th>Dirección</th>
                    <th>Lotes</th>
                    <th>Entrada</th>
                    <th>Salida</th>
                    <th>Motivo</th>
                    <th>Neto</th>
                    <th>R</th>
                  </tr>
                </thead>
                <tbody>
                  {hechas
                    .slice()
                    .reverse()
                    .map((o, i) => (
                      <tr key={i}>
                        <td>{o.direccion > 0 ? "Compra" : "Venta"}</td>
                        <td>{o.lotes}</td>
                        <td>
                          {fecha(o.entrada_t)} · {cifra(o.precio_entrada, 5)}
                        </td>
                        <td>
                          {fecha(o.salida_t)} · {cifra(o.precio_salida, 5)}
                        </td>
                        <td>{o.motivo}</td>
                        <td
                          className={
                            o.neto > 0 ? "gestion-ok" : "gestion-error"
                          }
                        >
                          {cifra(o.neto)}
                        </td>
                        <td>{cifra(o.r)}</td>
                      </tr>
                    ))}
                </tbody>
              </table>
            )}
          </Panel>
        </>
      )}
      <Pie />
    </div>
  );
}
