import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useMemo, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { Aviso, BarraProgreso, Pestanas, Tabla, type Columna } from "../diseno";
import { api, ESTADOS_FINALES, type Trabajo } from "../lienzo/api";
import {
  BacktestGrafico,
  ejeBase,
  tooltipBase,
  type PaletaGrafico,
} from "../resultados/BacktestGrafico";
import {
  gestion,
  type Calidad,
  type Descarga,
  type DetalleSimbolo,
  type EstadoRegimen,
  type MercadoDescarga,
  type Particion,
} from "./api";
import {
  FILTRO_INICIAL,
  fechaCorta,
  filtrarMercados,
  lineasCalidad,
  miles,
  spreadPorHora,
  type FiltroMercados,
} from "./logica";
import { NOMBRE_REGIMEN } from "../lienzo/Indicadores";
import { Navegacion, Pie } from "./Navegacion";
import "./gestion.css";

// --- ficha y calidad -----------------------------------------------------------------

const CAMPOS_FICHA: [string, string][] = [
  ["fuente_ficha", "Fuente de la ficha"],
  ["clase", "Clase"],
  ["punto", "Punto"],
  ["digitos", "Dígitos"],
  ["contrato", "Contrato (unidades por lote)"],
  ["divisa_beneficio", "Divisa de beneficio"],
  ["lote_min", "Lote mínimo"],
  ["lote_max", "Lote máximo"],
  ["lote_paso", "Paso de lote"],
  ["stops_nivel_min_puntos", "Distancia mínima de stops (puntos)"],
  ["comision_modo", "Comisión (modo)"],
  ["comision", "Comisión"],
  ["swap_modo", "Swap (modo)"],
  ["swap_largo", "Swap largo"],
  ["swap_corto", "Swap corto"],
  ["triple_swap_dia", "Triple swap"],
  ["zona_sesion", "Zona de la sesión"],
  ["cierre_diario", "Cierre diario"],
  ["vigente_desde", "Vigente desde"],
];

function Ficha({ ficha }: { ficha: NonNullable<DetalleSimbolo["ficha"]> }) {
  const sesiones = (ficha.sesiones as { dias: string[]; desde: string; hasta: string }[]) ?? [];
  return (
    <section className="panel">
      <h3 className="panel-titulo">Ficha y costes</h3>
      <dl className="gestion-ficha">
        {CAMPOS_FICHA.filter(([k]) => ficha[k] !== undefined && ficha[k] !== null).map(([k, t]) => (
          <div key={k}>
            <dt>{t}</dt>
            <dd className="cifras">{String(ficha[k])}</dd>
          </div>
        ))}
        <div>
          <dt>Sesiones</dt>
          <dd>
            {sesiones.map((s, i) => (
              <span key={i} className="gestion-sesion">
                {s.dias.join(", ")} {s.desde}–{s.hasta}
              </span>
            ))}
          </dd>
        </div>
        <div>
          <dt>Hash</dt>
          <dd className="cifras" title={ficha.hash}>
            {ficha.hash.slice(0, 12)}
          </dd>
        </div>
      </dl>
      {typeof ficha.nota === "string" && <p className="gestion-suave">{ficha.nota}</p>}
    </section>
  );
}

function GraficoSpread({ calidad }: { calidad: Calidad }) {
  const { horas, valores } = spreadPorHora(calidad);
  const opcion = useMemo(
    () => (p: PaletaGrafico) => ({
      animation: false,
      grid: { left: 48, right: 12, top: 16, bottom: 28 },
      tooltip: {
        trigger: "axis",
        valueFormatter: (v: unknown) => (typeof v === "number" ? v.toFixed(2) : "—"),
        ...tooltipBase(p),
      },
      xAxis: { type: "category", data: horas, ...ejeBase(p) },
      yAxis: { type: "value", name: calidad.spread_unidad ?? "", ...ejeBase(p) },
      series: [{ type: "bar", data: valores, itemStyle: { color: p.azul } }],
    }),
    [horas, valores, calidad.spread_unidad],
  );
  if (horas.length === 0) return null;
  return <BacktestGrafico opcion={opcion} etiqueta="Spread medio por hora del bróker" alto={180} />;
}

function PanelParticion({ p }: { p: Particion }) {
  const lineas = p.calidad ? lineasCalidad(p.calidad) : [];
  const total = p.barras_antes_del_corte + p.barras_holdout;
  return (
    <section className="panel">
      <h3 className="panel-titulo">
        {p.timeframe} · {p.fuente} · <span className="cifras">{p.dataset_id}</span>
      </h3>
      {p.nota && <p className="gestion-suave">{p.nota}</p>}
      <dl className="gestion-ficha">
        <div>
          <dt>Barras antes del corte</dt>
          <dd className="cifras">{miles(p.barras_antes_del_corte)}</dd>
        </div>
        <div>
          <dt>Barras del holdout</dt>
          <dd className="cifras">
            {miles(p.barras_holdout)}
            {total > 0 && (
              <span className="gestion-suave">
                {" "}
                (
                {((100 * p.barras_holdout) / total).toLocaleString("es-ES", {
                  maximumFractionDigits: 1,
                })}{" "}
                %)
              </span>
            )}
          </dd>
        </div>
        {p.calidad?.desde && (
          <div>
            <dt>Rango</dt>
            <dd className="cifras">
              {fechaCorta(p.calidad.desde)} a {fechaCorta(p.calidad.hasta)}
            </dd>
          </div>
        )}
      </dl>
      {lineas.length > 0 ? (
        <ul className="gestion-calidad">
          {lineas.map((l) => (
            <li key={l.nombre} className={`gestion-calidad-${l.nivel}`}>
              <span>{l.nombre}</span>
              <b className="cifras">{l.valor}</b>
              {l.detalle && <small className="gestion-suave">{l.detalle}</small>}
            </li>
          ))}
        </ul>
      ) : (
        <p className="gestion-suave">Sin reporte de calidad.</p>
      )}
      {p.calidad && <GraficoSpread calidad={p.calidad} />}
    </section>
  );
}

function PanelRegimen({ simbolo }: { simbolo: string }) {
  const [tf, setTf] = useState("H1");
  const q = useQuery({
    queryKey: ["datos", "regimen", simbolo, tf],
    queryFn: () => gestion.regimen(simbolo, tf),
    retry: false,
  });
  const a = q.data;
  const pct = (x: number | null | undefined) =>
    x === null || x === undefined
      ? "—"
      : `${(100 * x).toLocaleString("es-ES", { maximumFractionDigits: 0 })} %`;
  return (
    <section className="panel">
      <div className="gestion-proyecto">
        <h3 className="panel-titulo">Regímenes</h3>
        <select
          className="prop-campo"
          aria-label="Timeframe del régimen"
          value={tf}
          onChange={(e) => setTf(e.target.value)}
        >
          {["M15", "H1", "H4", "D1"].map((t) => (
            <option key={t}>{t}</option>
          ))}
        </select>
      </div>
      {q.isPending && <p className="gestion-suave">Clasificando…</p>}
      {q.isError && <p className="gestion-suave">{(q.error as Error).message}</p>}
      {a && (
        <>
          <p>
            Al corte del holdout:{" "}
            <b>
              {a.estado_al_corte ? (NOMBRE_REGIMEN[a.estado_al_corte] ?? a.estado_al_corte) : "—"}
            </b>
            {a.actual && (
              <span className="gestion-suave">
                {" "}
                · lleva {a.actual.barras} barras
                {a.actual.fatiga !== null &&
                  `, más que el ${pct(a.actual.fatiga)} de sus rachas anteriores`}
              </span>
            )}
          </p>
          <Tabla
            columnas={[
              {
                clave: "e",
                titulo: "Estado",
                celda: (x: EstadoRegimen) => NOMBRE_REGIMEN[x.estado] ?? x.estado,
              },
              {
                clave: "p",
                titulo: "Tiempo",
                numerica: true,
                celda: (x) => `${x.pct.toLocaleString("es-ES")} %`,
              },
              {
                clave: "d",
                titulo: "Duración media",
                numerica: true,
                celda: (x) => x.duracion_media ?? "—",
              },
              {
                clave: "h",
                titulo: "Hurst",
                numerica: true,
                celda: (x) => x.hurst_medio?.toFixed(2) ?? "—",
              },
              {
                clave: "n",
                titulo: "Entropía",
                numerica: true,
                celda: (x) => x.entropia?.toFixed(2) ?? "—",
              },
              {
                clave: "c",
                titulo: "Cambia en 5 barras",
                numerica: true,
                celda: (x) => pct(a.prob_cambio["5"]?.[a.estados.indexOf(x.estado)]),
              },
            ]}
            filas={a.por_estado}
          />
          <h4 className="gestion-subtitulo">Matriz de cambios (de una racha a la siguiente)</h4>
          <div className="gestion-tabla-alta">
            <table className="tabla gestion-matriz">
              <thead>
                <tr>
                  <th>Desde / hacia</th>
                  {a.estados.map((e) => (
                    <th key={e} className="num">
                      {NOMBRE_REGIMEN[e] ?? e}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {a.transicion_cambios.map((fila, i) => (
                  <tr key={a.estados[i]}>
                    <th>{NOMBRE_REGIMEN[a.estados[i] ?? ""] ?? a.estados[i]}</th>
                    {fila.map((x, j) => (
                      <td
                        key={j}
                        className="num cifras"
                        style={{
                          background: x
                            ? `color-mix(in srgb, var(--azul) ${Math.round(70 * x)}%, transparent)`
                            : undefined,
                        }}
                      >
                        {x === null ? "—" : pct(x)}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="gestion-suave">{a.aviso}</p>
        </>
      )}
    </section>
  );
}

/** La campaña (plan de la fase 9): la radiografía de todo el almacén, confirmada y validada. */
function PanelCampana() {
  const cliente = useQueryClient();
  const [error, setError] = useState<string | null>(null);
  const lista = useQuery({
    queryKey: ["trabajos", "campana"],
    queryFn: () => api.trabajos(),
    refetchInterval: (q) =>
      (q.state.data ?? []).some(
        (t) => (t.tipo === "campana" || t.tipo === "binarias") && !ESTADOS_FINALES.includes(t.estado),
      )
        ? 3000
        : false,
  });
  const suyos = (lista.data ?? []).filter((t) => t.tipo === "campana" || t.tipo === "binarias");
  const lanzar = async (tipo: "campana" | "binarias") => {
    setError(null);
    try {
      await api.lanzar({ tipo, opciones: {} });
      await cliente.invalidateQueries({ queryKey: ["trabajos", "campana"] });
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  };
  return (
    <section className="panel">
      <h3 className="panel-titulo">Campaña sobre todo el almacén</h3>
      <p className="gestion-suave">
        Busca ineficiencias en todos los activos (H1 y H4), las confirma en datos que no se usaron
        para encontrarlas, mira si cubren costes y valida sus estrategias. No abre el holdout.
        Relanzarla sigue por donde iba.
      </p>
      <button type="button" className="herramienta" onClick={() => void lanzar("campana")}>
        Lanzar la campaña
      </button>
      <button type="button" className="herramienta" onClick={() => void lanzar("binarias")}>
        Lanzar la campaña binaria
      </button>
      <p className="gestion-suave">
        La binaria mide los patrones como opciones binarias en M5 y M15 (vencimientos de 1, 3 y 5
        barras, pago del 80 %) sobre el forex y el oro. Forja no ejecuta contratos.
      </p>
      {error && <Aviso nivel="error">{error}</Aviso>}
      <ul>
        {suyos.slice(0, 3).map((t) => (
          <li key={t.id}>
            {t.tipo === "binarias" ? "Campaña binaria" : "Campaña"} · {t.estado}
            {t.estado === "hecho" && typeof t.resultado?.carpeta === "string" && (
              <>
                {" · "}
                <a href={`/resultados?ruta=${encodeURIComponent(t.resultado.carpeta)}`}>Ver</a>
              </>
            )}
          </li>
        ))}
      </ul>
    </section>
  );
}

/** La radiografía del activo (análisis de mercado): un trabajo en la cola y su resultado. */
function PanelRadiografia({ simbolo }: { simbolo: string }) {
  const cliente = useQueryClient();
  const [tf, setTf] = useState("H1");
  const [error, setError] = useState<string | null>(null);
  const lista = useQuery({
    queryKey: ["trabajos", "mercado", simbolo],
    queryFn: () => api.trabajos(),
    refetchInterval: (q) =>
      (q.state.data ?? []).some(
        (t) => (t.tipo === "mercado" || t.tipo === "escaner") && !ESTADOS_FINALES.includes(t.estado),
      )
        ? 1500
        : false,
  });
  const suyos = (lista.data ?? []).filter(
    (t) => (t.tipo === "mercado" || t.tipo === "escaner") && t.opciones.data === simbolo,
  );
  const lanzar = async (tipo: "mercado" | "escaner") => {
    setError(null);
    try {
      await api.lanzar({ tipo, opciones: { data: simbolo, tf } });
      await cliente.invalidateQueries({ queryKey: ["trabajos", "mercado", simbolo] });
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  };
  return (
    <section className="panel">
      <h3 className="panel-titulo">Investigar el mercado</h3>
      <p className="gestion-suave">
        Busca ineficiencias en {simbolo}: día, hora, sesiones, gaps, rachas, velas, señales y
        regímenes, con Benjamini-Hochberg y estabilidad en tercios.
      </p>
      <select
        className="prop-campo"
        aria-label="Timeframe de la radiografía"
        value={tf}
        onChange={(e) => setTf(e.target.value)}
      >
        {["M15", "H1", "H4", "D1"].map((x) => (
          <option key={x}>{x}</option>
        ))}
      </select>
      <button type="button" className="herramienta" onClick={() => void lanzar("mercado")}>
        Radiografía
      </button>
      <button type="button" className="herramienta" onClick={() => void lanzar("escaner")}>
        Escanear las 8 familias
      </button>
      {error && <Aviso nivel="error">{error}</Aviso>}
      <ul>
        {suyos.slice(0, 5).map((t) => (
          <li key={t.id}>
            {t.tipo === "escaner" ? "Escáner" : "Radiografía"} {String(t.opciones.tf ?? "")} ·{" "}
            {t.estado}
            {t.estado === "hecho" && typeof t.resultado?.carpeta === "string" && (
              <>
                {" · "}
                <a href={`/resultados?ruta=${encodeURIComponent(t.resultado.carpeta)}`}>Ver</a>
              </>
            )}
          </li>
        ))}
      </ul>
    </section>
  );
}

function DetalleDeSimbolo({ simbolo }: { simbolo: string }) {
  const d = useQuery({
    queryKey: ["datos", "simbolo", simbolo],
    queryFn: () => gestion.simbolo(simbolo),
  });
  if (d.isPending) return <p className="gestion-suave">Leyendo {simbolo}…</p>;
  if (d.isError) return <Aviso nivel="error">{(d.error as Error).message}</Aviso>;
  const x = d.data;
  return (
    <div className="gestion-detalle">
      <div className="gestion-proyecto">
        <h2 className="panel-titulo">{x.simbolo}</h2>
        <span className="gestion-suave">
          {x.corte
            ? `holdout desde ${fechaCorta(x.corte)} · abierto ${x.aperturas_holdout} ${x.aperturas_holdout === 1 ? "vez" : "veces"}`
            : "sin corte del holdout todavía (se fija con el primer uso)"}
        </span>
      </div>
      <p className="gestion-suave">
        Del holdout se cuentan las barras, pero no se dibujan (ADR-0037).
      </p>
      {x.ficha ? (
        <Ficha ficha={x.ficha} />
      ) : (
        <Aviso nivel="advertencia" titulo="Sin ficha">
          Sin ficha no hay costes, así que este símbolo no se simula.
        </Aviso>
      )}
      <PanelRegimen simbolo={x.simbolo} />
      {x.ficha && <PanelRadiografia simbolo={x.simbolo} />}
      {x.particiones.map((p) => (
        <PanelParticion key={`${p.dataset_id}-${p.timeframe}`} p={p} />
      ))}
    </div>
  );
}

function Almacen() {
  const catalogo = useQuery({ queryKey: ["datos", "catalogo"], queryFn: gestion.catalogo });
  const [busqueda, setBusqueda] = useSearchParams();
  const [texto, setTexto] = useState("");
  const elegido = busqueda.get("simbolo") ?? catalogo.data?.[0]?.simbolo ?? null;
  const lista = (catalogo.data ?? []).filter((s) =>
    s.simbolo.toLowerCase().includes(texto.trim().toLowerCase()),
  );
  return (
    <div className="gestion-datos">
      <aside className="panel gestion-lista">
        <input
          className="prop-campo"
          placeholder="Buscar símbolo"
          aria-label="Buscar símbolo"
          value={texto}
          onChange={(e) => setTexto(e.target.value)}
        />
        {catalogo.isError && <Aviso nivel="error">{(catalogo.error as Error).message}</Aviso>}
        {catalogo.data?.length === 0 && (
          <p className="gestion-suave">El almacén está vacío: descarga o importa un mercado.</p>
        )}
        <ul>
          {lista.map((s) => (
            <li key={s.simbolo}>
              <button
                type="button"
                className={`paleta-flujo${s.simbolo === elegido ? " paleta-flujo-actual" : ""}`}
                onClick={() => setBusqueda({ simbolo: s.simbolo }, { replace: true })}
              >
                <b>{s.simbolo}</b>
                <span className="gestion-suave">
                  {s.clase ?? "sin ficha"} · {s.datasets.flatMap((d) => d.timeframes).join(", ")}
                </span>
              </button>
            </li>
          ))}
        </ul>
      </aside>
      {elegido && <DetalleDeSimbolo simbolo={elegido} />}
    </div>
  );
}

// --- descargas -----------------------------------------------------------------------

function TrabajoDescarga({ t }: { t: Trabajo }) {
  const cliente = useQueryClient();
  const final = ESTADOS_FINALES.includes(t.estado);
  const r = t.resultado ?? {};
  const alertas = Array.isArray(r.alertas) ? (r.alertas as string[]) : [];
  return (
    <li className={`trabajo trabajo-${t.estado}`}>
      <div className="trabajo-cabecera">
        <b>{String(t.opciones.simbolo ?? "")}</b>
        <span>{String(t.opciones.fuente ?? "")}</span>
        <span className="trabajo-estado">{t.estado.replace("_", " ")}</span>
      </div>
      {!final && (
        <>
          <BarraProgreso
            valor={t.avance?.fraccion ?? 0}
            etiqueta={t.avance ? `${t.avance.paso}/${t.avance.pasos}` : "En cola"}
          />
          <button
            type="button"
            className="prop-enlace"
            onClick={() =>
              void api
                .cancelar(t.id)
                .then(() => cliente.invalidateQueries({ queryKey: ["trabajos"] }))
            }
          >
            Cancelar
          </button>
        </>
      )}
      {t.error && <p className="prop-error">{t.error}</p>}
      {t.estado === "hecho" && (
        <p className="gestion-suave">
          {r.ya_existia ? "Ya estaba" : "Guardado"}: dataset {String(r.dataset_id)},{" "}
          {miles(Number(r.filas))} barras; holdout desde {fechaCorta(String(r.corte))}.
        </p>
      )}
      {alertas.length > 0 && (
        <Aviso nivel="advertencia" titulo="Alertas de calidad: revísalas antes de usarlo">
          {alertas.join(" · ")}
        </Aviso>
      )}
    </li>
  );
}

const COLUMNAS_DESCARGAS: Columna<Descarga>[] = [
  {
    clave: "cuando",
    titulo: "Cuándo",
    celda: (d) => <span className="cifras">{fechaCorta(d.cuando)}</span>,
  },
  { clave: "simbolo", titulo: "Símbolo", celda: (d) => d.simbolo },
  { clave: "fuente", titulo: "Fuente", celda: (d) => d.fuente },
  { clave: "filas", titulo: "Barras", numerica: true, celda: (d) => miles(d.filas) },
  {
    clave: "rango",
    titulo: "Rango",
    celda: (d) => (
      <span className="cifras">
        {d.desde.slice(0, 10)} a {d.hasta.slice(0, 10)}
      </span>
    ),
  },
  {
    clave: "alertas",
    titulo: "Alertas",
    celda: (d) =>
      d.alertas.length ? <span className="gestion-error">{d.alertas.join(" · ")}</span> : "—",
  },
];

function Descargas() {
  const cliente = useQueryClient();
  const mercados = useQuery({ queryKey: ["datos", "mercados"], queryFn: gestion.mercados });
  const registro = useQuery({ queryKey: ["datos", "descargas"], queryFn: gestion.descargas });
  const trabajos = useQuery({
    queryKey: ["trabajos", "descargas"],
    queryFn: () => api.trabajos(),
    refetchInterval: (q) =>
      (q.state.data ?? []).some(
        (t) => t.tipo === "descargar" && !ESTADOS_FINALES.includes(t.estado),
      )
        ? 2000
        : false,
  });
  const [filtro, setFiltro] = useState<FiltroMercados>(FILTRO_INICIAL);
  const [pendiente, setPendiente] = useState<MercadoDescarga | null>(null);
  const [error, setError] = useState<string | null>(null);
  const lista = filtrarMercados(mercados.data ?? [], filtro);
  const enMarcha = (trabajos.data ?? []).filter((t) => t.tipo === "descargar");

  const lanzar = async (m: MercadoDescarga) => {
    setError(null);
    try {
      await api.lanzar({ tipo: "descargar", opciones: { fuente: m.fuente, simbolo: m.simbolo } });
      setPendiente(null);
      await cliente.invalidateQueries({ queryKey: ["trabajos"] });
    } catch (x) {
      setError(x instanceof Error ? x.message : String(x));
    }
  };

  const columnas: Columna<MercadoDescarga>[] = [
    { clave: "simbolo", titulo: "Símbolo", celda: (m) => <b>{m.simbolo}</b> },
    { clave: "descripcion", titulo: "Descripción", celda: (m) => m.descripcion },
    { clave: "clase", titulo: "Clase", celda: (m) => m.clase },
    { clave: "fuente", titulo: "Fuente", celda: (m) => m.fuente },
    { clave: "prioridad", titulo: "P", numerica: true, celda: (m) => m.prioridad },
    { clave: "desde", titulo: "Desde", celda: (m) => <span className="cifras">{m.desde}</span> },
    {
      clave: "estado",
      titulo: "",
      celda: (m) =>
        m.descargado ? (
          <span className="gestion-ok">En el almacén</span>
        ) : (
          <button type="button" className="herramienta" onClick={() => setPendiente(m)}>
            Descargar
          </button>
        ),
    },
  ];

  return (
    <div className="gestion-descargas">
      {pendiente && (
        <Aviso nivel="advertencia" titulo={`Descargar ${pendiente.simbolo} (${pendiente.fuente})`}>
          <p>
            Baja todo el histórico M1 desde {pendiente.desde}: puede tardar horas. Pasa por la
            calidad y, si es el primer dataset del activo, fija su corte del holdout para siempre
            (ADR-0003). Las descargas van de una en una y no frenan a los demás trabajos.
          </p>
          <div className="gestion-form">
            <button
              type="button"
              className="herramienta herramienta-principal"
              onClick={() => void lanzar(pendiente)}
            >
              Confirmar descarga
            </button>
            <button type="button" className="herramienta" onClick={() => setPendiente(null)}>
              No
            </button>
          </div>
        </Aviso>
      )}
      {error && <Aviso nivel="error">{error}</Aviso>}
      {enMarcha.length > 0 && (
        <section className="panel">
          <h3 className="panel-titulo">Descargas lanzadas</h3>
          <ul className="trabajos-lista">
            {enMarcha.map((t) => (
              <TrabajoDescarga key={t.id} t={t} />
            ))}
          </ul>
        </section>
      )}
      <section className="panel">
        <h3 className="panel-titulo">Catálogo de mercados</h3>
        <div className="gestion-fila">
          <input
            className="prop-campo"
            placeholder="Buscar"
            aria-label="Buscar mercado"
            value={filtro.texto}
            onChange={(e) => setFiltro({ ...filtro, texto: e.target.value })}
          />
          <select
            className="prop-campo"
            aria-label="Prioridad"
            value={filtro.prioridad}
            onChange={(e) =>
              setFiltro({
                ...filtro,
                prioridad: Number(e.target.value) as FiltroMercados["prioridad"],
              })
            }
          >
            <option value={0}>Todas las prioridades</option>
            <option value={1}>Prioridad 1</option>
            <option value={2}>Hasta la 2</option>
            <option value={3}>Hasta la 3</option>
          </select>
          <select
            className="prop-campo"
            aria-label="Fuente"
            value={filtro.fuente}
            onChange={(e) =>
              setFiltro({ ...filtro, fuente: e.target.value as FiltroMercados["fuente"] })
            }
          >
            <option value="">Todas las fuentes</option>
            <option value="dukascopy">Dukascopy</option>
            <option value="binance">Binance</option>
          </select>
          <label className="gestion-check">
            <input
              type="checkbox"
              checked={filtro.pendientes}
              onChange={(e) => setFiltro({ ...filtro, pendientes: e.target.checked })}
            />
            Solo los que faltan
          </label>
          <span className="gestion-suave cifras">
            {lista.length} de {mercados.data?.length ?? 0}
          </span>
        </div>
        <div className="gestion-tabla-alta">
          <Tabla columnas={columnas} filas={lista} vacio="Ningún mercado con ese filtro." />
        </div>
      </section>
      <section className="panel">
        <h3 className="panel-titulo">Últimas descargas</h3>
        <Tabla
          columnas={COLUMNAS_DESCARGAS}
          filas={registro.data ?? []}
          vacio="Aún no se ha descargado nada."
        />
      </section>
      <p className="gestion-suave">
        Los datos de Dukascopy y Binance son para uso personal, según sus términos.
      </p>
    </div>
  );
}

/** `/datos`: el almacén (catálogo, ficha, costes y calidad de cada símbolo) y las descargas. */
export function PaginaDatos() {
  return (
    <div className="gestion">
      <Navegacion titulo="Datos" />
      <Pestanas
        pestanas={[
          { id: "almacen", titulo: "Almacén", contenido: <Almacen /> },
          { id: "descargas", titulo: "Descargar", contenido: <Descargas /> },
          { id: "campana", titulo: "Campaña", contenido: <PanelCampana /> },
        ]}
      />
      <Pie />
    </div>
  );
}
