/** Pantallas de la fase 6a: prop firm, portafolio (Correlation Lab y supervisor) y watchdog. Leen
 * los JSON que dejan `forja propfirm`, `forja portafolio` y `forja vigilar`. */
import { useCallback } from "react";
import { Aviso, Panel, Pestanas, Tabla } from "../diseno";
import { BacktestGrafico, ejeBase, tooltipBase, type PaletaGrafico } from "./BacktestGrafico";
import { tiene, useFichero, type Carpeta } from "./datos";
import "./estres.css";

export function pctTexto(x: number | null | undefined, decimales = 1): string {
  return x === null || x === undefined || !Number.isFinite(x) ? "—" : `${(100 * x).toFixed(decimales)} %`;
}

function num(x: number | null | undefined, decimales = 2): string {
  return x === null || x === undefined || !Number.isFinite(x) ? "—" : x.toFixed(decimales);
}

/* ---------- Prop firm ---------- */

interface Sim {
  factor_riesgo: number;
  p_pasar: number;
  p_violar: Record<string, number>;
  p_sin_terminar: number;
  dias_pasar: Record<string, number>;
  pago_medio: number;
  intentos_medios: number | null;
  coste_por_pase: number | null;
}

interface DatosProp {
  simbolo: string;
  tf: string;
  tramo: string;
  desde: string;
  hasta: string;
  perfil: { nombre: string; capital: number; tarifa: number };
  dias: number;
  dias_operados: number;
  ajuste: Sim[];
  confirmado: Sim;
  fin_de_semana: number;
  avisos: string[];
}

export function PantallaPropFirm({ carpeta }: { carpeta: Carpeta }) {
  const hay = tiene(carpeta, "propfirm.json");
  const datos = useFichero<DatosProp>(carpeta.carpeta, "propfirm.json", hay);
  const d = datos.data;
  if (!hay) return <Aviso nivel="error">Este resultado no tiene propfirm.json.</Aviso>;
  if (!d) return <p>Cargando…</p>;
  const c = d.confirmado;
  return (
    <>
      <Aviso nivel={c.p_pasar >= 0.5 ? "info" : "advertencia"} titulo={d.perfil.nombre}>
        Con el riesgo ×{c.factor_riesgo} (confirmado con el motor), pasa el challenge un{" "}
        {pctTexto(c.p_pasar)} de las veces
        {c.coste_por_pase !== null ? `; el coste medio por pase es ${num(c.coste_por_pase, 0)}` : ""}.
        Primer pago medio: {num(c.pago_medio, 0)}.
      </Aviso>
      {d.avisos.map((a) => (
        <Aviso key={a} nivel="advertencia">
          {a}
        </Aviso>
      ))}
      <Panel titulo="Riesgo y probabilidad de pasar">
        <Tabla
          columnas={[
            { clave: "f", titulo: "Riesgo", celda: (s: Sim) => `×${s.factor_riesgo}`, numerica: true },
            { clave: "p", titulo: "Pasa", celda: (s: Sim) => pctTexto(s.p_pasar), numerica: true },
            { clave: "d", titulo: "Viola diaria", celda: (s: Sim) => pctTexto(s.p_violar.diaria), numerica: true },
            { clave: "t", titulo: "Viola total", celda: (s: Sim) => pctTexto(s.p_violar.total), numerica: true },
            { clave: "ti", titulo: "Sin tiempo", celda: (s: Sim) => pctTexto(s.p_violar.tiempo), numerica: true },
            { clave: "st", titulo: "Sin terminar", celda: (s: Sim) => pctTexto(s.p_sin_terminar), numerica: true },
            { clave: "m", titulo: "Días (mediana)", celda: (s: Sim) => num(s.dias_pasar.mediana, 0), numerica: true },
            { clave: "c", titulo: "Coste por pase", celda: (s: Sim) => num(s.coste_por_pase, 0), numerica: true },
          ]}
          filas={d.ajuste}
        />
        <p className="estres-nota">
          {d.dias} días del {d.tramo === "prueba" ? "tramo de prueba (fuera de muestra)" : "periodo anterior al holdout"}{" "}
          ({d.dias_operados} operados), del {d.desde.slice(0, 10)} al {d.hasta.slice(0, 10)}, remuestreados por
          bloques de días. El mejor riesgo se confirma con el motor real.
        </p>
      </Panel>
    </>
  );
}

/* ---------- Portafolio y Correlation Lab ---------- */

interface Metricas {
  retorno: number;
  retorno_anual: number;
  volatilidad: number;
  sharpe: number;
  max_dd: number;
}

interface DatosPortafolio {
  miembros: { nombre: string; simbolo: string; tf: string; veredicto: string | null }[];
  desde: string;
  hasta: string;
  dias: number;
  metodo: string;
  pesos: Record<string, number>;
  metricas: Record<string, Metricas>;
  equity: Record<string, number[]> & { fechas: string[] };
  correlacion: { pearson: number[][]; spearman: number[][]; diferencia: number[][] };
  coincidencia_drawdowns: number[][];
  en_drawdown_a_la_vez: number;
  peores_episodios: { inicio: string; valle: string; fin: string | null; profundidad: number; aportes: Record<string, number> }[];
  riesgo: { sigma_diaria: number; parte: Record<string, number> };
  walk_forward: { optimizado: Metricas; iguales: Metricas; gana_optimizado: boolean } | null;
  montecarlo: { retorno: Record<string, number>; max_dd: Record<string, number>; p_perdida: number };
  deja_uno_fuera: Record<string, Metricas>;
  perfiles: { nombre: string; perfil: string; estilo: string; correlacion_media: number }[];
  riesgo_repartido: Record<string, number> | null;
  supervisor?: { estilos: Record<string, string>; pesos: Record<string, number>; supervisada: Metricas; sin_supervisar: Metricas };
  kill_switch?: { escalones: [number, string][]; con: Metricas; sin: Metricas; dias: Record<string, number>; nota: string };
  avisos: string[];
}

function Matriz({ nombres, valores }: { nombres: string[]; valores: number[][] }) {
  return (
    <div className="tabla-envoltura">
      <table className="tabla">
        <thead>
          <tr>
            <th />
            {nombres.map((n) => (
              <th key={n}>{n}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {nombres.map((n, i) => (
            <tr key={n}>
              <th>{n}</th>
              {nombres.map((m, j) => (
                <td key={m} className="cifras">
                  {num(valores[i]?.[j])}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function EquityConjunta({ d }: { d: DatosPortafolio }) {
  const nombres = ["conjunto", ...d.miembros.map((m) => m.nombre)];
  const opcion = useCallback(
    (p: PaletaGrafico) => ({
      animation: false,
      grid: { left: 60, right: 24, top: 30, bottom: 40 },
      tooltip: { trigger: "axis", ...tooltipBase(p) },
      legend: { textStyle: { color: p.texto } },
      xAxis: { type: "category", data: d.equity.fechas, ...ejeBase(p) },
      yAxis: { type: "value", scale: true, ...ejeBase(p) },
      dataZoom: [{ type: "inside" }],
      series: nombres.map((n, i) => ({
        name: n,
        type: "line",
        showSymbol: false,
        data: d.equity[n],
        lineStyle: { width: i === 0 ? 2 : 1 },
      })),
    }),
    [d],
  );
  return <BacktestGrafico opcion={opcion} etiqueta="Equity del conjunto y de cada estrategia" alto={340} />;
}

function filaMetricas(nombre: string, m: Metricas | undefined) {
  return { nombre, m };
}

function TablaMetricas({ filas }: { filas: { nombre: string; m: Metricas | undefined }[] }) {
  return (
    <Tabla
      columnas={[
        { clave: "n", titulo: "", celda: (f) => f.nombre },
        { clave: "r", titulo: "Retorno anual", celda: (f) => pctTexto(f.m?.retorno_anual), numerica: true },
        { clave: "v", titulo: "Volatilidad", celda: (f) => pctTexto(f.m?.volatilidad), numerica: true },
        { clave: "s", titulo: "Sharpe", celda: (f) => num(f.m?.sharpe), numerica: true },
        { clave: "d", titulo: "DD máx.", celda: (f) => pctTexto(f.m?.max_dd), numerica: true },
      ]}
      filas={filas}
    />
  );
}

export function PantallaPortafolio({ carpeta }: { carpeta: Carpeta }) {
  const hay = tiene(carpeta, "portafolio.json");
  const datos = useFichero<DatosPortafolio>(carpeta.carpeta, "portafolio.json", hay);
  const d = datos.data;
  if (!hay) return <Aviso nivel="error">Este resultado no tiene portafolio.json.</Aviso>;
  if (!d) return <p>Cargando…</p>;
  const nombres = d.miembros.map((m) => m.nombre);
  const c = d.metricas.conjunto;
  return (
    <>
      <Aviso nivel="info" titulo={`${nombres.length} estrategias · ${d.metodo}`}>
        {d.dias} días en común, del {d.desde} al {d.hasta}. Conjunto: Sharpe {num(c?.sharpe)}, DD máx.{" "}
        {pctTexto(c?.max_dd)}.
      </Aviso>
      {d.avisos.map((a) => (
        <Aviso key={a} nivel="advertencia">
          {a}
        </Aviso>
      ))}
      <Pestanas
        pestanas={[
          {
            id: "resumen",
            titulo: "Resumen",
            contenido: (
              <Panel titulo="Pesos y métricas">
                <Tabla
                  columnas={[
                    { clave: "n", titulo: "Estrategia", celda: (m: DatosPortafolio["miembros"][number]) => m.nombre },
                    { clave: "v", titulo: "Veredicto", celda: (m) => m.veredicto ?? "sin validar" },
                    { clave: "w", titulo: "Peso", celda: (m) => pctTexto(d.pesos[m.nombre]), numerica: true },
                    { clave: "s", titulo: "Sharpe", celda: (m) => num(d.metricas[m.nombre]?.sharpe), numerica: true },
                    { clave: "r", titulo: "Riesgo propio", celda: (m) => pctTexto(d.riesgo.parte[m.nombre]), numerica: true },
                    ...(d.riesgo_repartido
                      ? [{ clave: "rr", titulo: "Riesgo por operación", numerica: true,
                           celda: (m: DatosPortafolio["miembros"][number]) => `${num(d.riesgo_repartido?.[m.nombre])} %` }]
                      : []),
                  ]}
                  filas={d.miembros}
                />
                <TablaMetricas
                  filas={[filaMetricas("Conjunto", d.metricas.conjunto), filaMetricas("A partes iguales", d.metricas.iguales)]}
                />
              </Panel>
            ),
          },
          { id: "equity", titulo: "Equity conjunta", contenido: <Panel titulo="Equity"><EquityConjunta d={d} /></Panel> },
          {
            id: "correlaciones",
            titulo: "Correlaciones",
            contenido: (
              <>
                <Panel titulo="Pearson">
                  <Matriz nombres={nombres} valores={d.correlacion.pearson} />
                </Panel>
                <Panel titulo="Spearman">
                  <Matriz nombres={nombres} valores={d.correlacion.spearman} />
                </Panel>
                <Panel titulo="Diferencia (Spearman − Pearson)">
                  <Matriz nombres={nombres} valores={d.correlacion.diferencia} />
                </Panel>
              </>
            ),
          },
          {
            id: "descorrelacion",
            titulo: "Descorrelación",
            contenido: (
              <>
                <Panel titulo="Drawdowns a la vez (Jaccard)">
                  <Matriz nombres={nombres} valores={d.coincidencia_drawdowns} />
                  <p className="estres-nota">
                    Días en que todas están en drawdown a la vez (más de un 2 %): {d.en_drawdown_a_la_vez}.
                  </p>
                </Panel>
                <Panel titulo="Peores episodios del conjunto">
                  <Tabla
                    columnas={[
                      { clave: "i", titulo: "Inicio", celda: (e: DatosPortafolio["peores_episodios"][number]) => e.inicio },
                      { clave: "v", titulo: "Valle", celda: (e) => e.valle },
                      { clave: "f", titulo: "Recuperado", celda: (e) => e.fin ?? "aún no" },
                      { clave: "p", titulo: "Profundidad", celda: (e) => pctTexto(e.profundidad), numerica: true },
                    ]}
                    filas={d.peores_episodios}
                  />
                </Panel>
              </>
            ),
          },
          {
            id: "perfiles",
            titulo: "Perfiles",
            contenido: (
              <Panel titulo="Estructural (la huella) y empírico (la correlación)">
                <Tabla
                  columnas={[
                    { clave: "n", titulo: "Estrategia", celda: (p: DatosPortafolio["perfiles"][number]) => p.nombre },
                    { clave: "p", titulo: "Perfil", celda: (p) => p.perfil },
                    { clave: "e", titulo: "Estilo", celda: (p) => p.estilo },
                    { clave: "c", titulo: "Correlación media", celda: (p) => num(p.correlacion_media), numerica: true },
                  ]}
                  filas={d.perfiles}
                />
              </Panel>
            ),
          },
          {
            id: "riesgo",
            titulo: "Riesgo",
            contenido: (
              <>
                <Panel titulo="Sin cada estrategia (leave-one-out)">
                  <TablaMetricas filas={nombres.map((n) => filaMetricas(`Sin ${n}`, d.deja_uno_fuera[n]))} />
                </Panel>
                <Panel titulo="Monte Carlo conjunto (bloques de días enteros)">
                  <p>
                    Retorno del periodo: p5 {pctTexto(d.montecarlo.retorno.p5)}, mediana {pctTexto(d.montecarlo.retorno.p50)}, p95{" "}
                    {pctTexto(d.montecarlo.retorno.p95)}. DD máx. mediano {pctTexto(d.montecarlo.max_dd.p50)}. Probabilidad de
                    acabar en pérdidas: {pctTexto(d.montecarlo.p_perdida)}.
                  </p>
                </Panel>
                {d.walk_forward && (
                  <Panel titulo="Pesos optimizados frente a 1/N, fuera de muestra">
                    <TablaMetricas
                      filas={[filaMetricas(d.metodo, d.walk_forward.optimizado), filaMetricas("1/N", d.walk_forward.iguales)]}
                    />
                  </Panel>
                )}
              </>
            ),
          },
          ...(d.supervisor || d.kill_switch
            ? [
                {
                  id: "supervisor",
                  titulo: "Supervisor",
                  contenido: (
                    <>
                      {d.supervisor && (
                        <Panel titulo="Reparto por estilo y encendido por régimen">
                          <TablaMetricas
                            filas={[filaMetricas("Supervisada", d.supervisor.supervisada), filaMetricas("Sin supervisar", d.supervisor.sin_supervisar)]}
                          />
                          <p className="estres-nota">
                            {Object.entries(d.supervisor.estilos)
                              .map(([n, e]) => `${n}: ${e} (${pctTexto(d.supervisor?.pesos[n])})`)
                              .join(" · ")}
                          </p>
                        </Panel>
                      )}
                      {d.kill_switch && (
                        <Panel titulo="Kill switch de la cartera">
                          <TablaMetricas filas={[filaMetricas("Con kill switch", d.kill_switch.con), filaMetricas("Sin él", d.kill_switch.sin)]} />
                          <p className="estres-nota">
                            Escalones: {d.kill_switch.escalones.map(([u, a]) => `${u} % ${a}`).join(", ")}. Días con riesgo a la mitad{" "}
                            {d.kill_switch.dias.mitad}, parados {d.kill_switch.dias.parada}, detenidos {d.kill_switch.dias.detenida}.{" "}
                            {d.kill_switch.nota}
                          </p>
                        </Panel>
                      )}
                    </>
                  ),
                },
              ]
            : []),
        ]}
      />
    </>
  );
}

/* ---------- Watchdog ---------- */

interface DatosVigilancia {
  estrategia: string;
  simbolo: string;
  desde: string;
  hasta: string;
  alerta: boolean;
  resultado: {
    n_motor: number;
    n_mt5: number;
    coincidentes: number;
    pct_coincidencia: number;
    neto_motor: number;
    neto_mt5: number;
    primera_divergencia: string;
  };
  avisos: string[];
}

export function PantallaVigilancia({ carpeta }: { carpeta: Carpeta }) {
  const hay = tiene(carpeta, "vigilancia.json");
  const datos = useFichero<DatosVigilancia>(carpeta.carpeta, "vigilancia.json", hay);
  const d = datos.data;
  if (!hay) return <Aviso nivel="error">Este resultado no tiene vigilancia.json.</Aviso>;
  if (!d) return <p>Cargando…</p>;
  const r = d.resultado;
  return (
    <>
      <Aviso nivel={d.alerta ? "error" : "info"} titulo={`${d.estrategia} · ${d.simbolo}`}>
        {d.alerta
          ? `El EA se separa de lo esperado: ${r.primera_divergencia}`
          : "El EA hace lo que el motor esperaba."}{" "}
        Desde el {d.desde} hasta el {d.hasta.slice(0, 10)}.
      </Aviso>
      {d.avisos.map((a) => (
        <Aviso key={a} nivel="advertencia">
          {a}
        </Aviso>
      ))}
      <Panel titulo="Esperado frente a hecho">
        <p className="cifras">
          Esperadas {r.n_motor}, hechas {r.n_mt5}, coinciden {r.coincidentes} ({num(r.pct_coincidencia, 1)} %). Neto: motor{" "}
          {num(r.neto_motor)}, EA {num(r.neto_mt5)}.
        </p>
      </Panel>
    </>
  );
}
