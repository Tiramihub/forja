import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type ReactNode } from "react";
import { Aviso, InsigniaVeredicto, Panel, Pestanas, Tabla, type Columna } from "../diseno";
import { api, ESTADOS_FINALES, type Trabajo } from "../lienzo/api";
import { tiene, useFichero, type Carpeta } from "./datos";
import {
  confirmaExamen,
  ETIQUETA_ESTADO,
  nombreParaConfirmar,
  useEstadoExamen,
  type Capa,
  type Examen,
  type Informe,
  type Tramo,
} from "./validacion";

const num = (x: number | null | undefined, d = 2) =>
  x === null || x === undefined ? "—" : x.toFixed(d);
const fecha = (ns: number) => new Date(ns / 1e6).toISOString().slice(0, 10);

const COLUMNAS_CAPA: Columna<Capa>[] = [
  { clave: "nombre", titulo: "Capa", celda: (c) => c.nombre },
  {
    clave: "estado",
    titulo: "Estado",
    celda: (c) => (
      <span className={`estado-capa estado-${c.estado}`}>{ETIQUETA_ESTADO[c.estado]}</span>
    ),
  },
  {
    clave: "explicacion",
    titulo: "Qué ha medido",
    celda: (c) => c.explicacion,
  },
];

function columnasTramo<T>(sel: (f: T) => Tramo, primera: Columna<T>[]): Columna<T>[] {
  return [
    ...primera,
    {
      clave: "o",
      titulo: "Operaciones",
      numerica: true,
      celda: (f) => sel(f).operaciones,
    },
    {
      clave: "n",
      titulo: "Neto",
      numerica: true,
      celda: (f) => num(sel(f).neto),
    },
    { clave: "pf", titulo: "PF", numerica: true, celda: (f) => num(sel(f).pf) },
    {
      clave: "s",
      titulo: "Sharpe",
      numerica: true,
      celda: (f) => num(sel(f).sharpe),
    },
    {
      clave: "d",
      titulo: "DD máx. %",
      numerica: true,
      celda: (f) => num(sel(f).max_dd_pct),
    },
  ];
}

function TablaTramos({ informe }: { informe: Informe }) {
  const filas: [string, Tramo][] = [
    ["Entrenamiento", informe.tramos.entrenamiento],
    ["Prueba", informe.tramos.prueba],
    ["Total (sin holdout)", informe.tramos.total],
  ];
  return (
    <Tabla
      filas={filas}
      columnas={columnasTramo<[string, Tramo]>(
        ([, t]) => t,
        [
          { clave: "t", titulo: "Tramo", celda: ([n]) => n },
          {
            clave: "p",
            titulo: "Periodo",
            celda: ([, t]) => `${fecha(t.desde)} a ${fecha(t.hasta)}`,
          },
        ],
      )}
    />
  );
}

function Dato({ t, v }: { t: string; v: ReactNode }) {
  return (
    <div>
      <dt>{t}</dt>
      <dd className="cifras">{v}</dd>
    </div>
  );
}

function Significacion({ informe }: { informe: Informe }) {
  const { dsr, azar, pbo } = informe;
  return (
    <Panel titulo="Significación">
      <dl className="resultado-ficha">
        <Dato t="N de la familia" v={String(informe.pruebas_familia)} />
        {dsr && (
          <Dato
            t="Deflated Sharpe"
            v={`${num(dsr.dsr, 3)} · ${dsr.pasa ? "pasa" : "no pasa"} · N efectiva ${dsr.n_efectiva}`}
          />
        )}
        {azar && (
          <Dato
            t="Contra el azar"
            v={`p = ${num(azar.p, 3)} · percentil ${num(azar.percentil, 1)} · ${azar.pasa ? "pasa" : "no pasa"}`}
          />
        )}
        {pbo && (
          <Dato
            t="PBO"
            v={
              pbo.aplica
                ? `${num(pbo.pbo, 2)} con ${pbo.variantes} variantes · ${pbo.pasa ? "pasa" : "no pasa"}`
                : "no aplica (sin optimización)"
            }
          />
        )}
      </dl>
    </Panel>
  );
}

function Robustez({ informe }: { informe: Informe }) {
  const { sensibilidad: s, montecarlo: m } = informe;
  return (
    <>
      {s && (
        <Panel titulo={`Sensibilidad (±${s.pct} %, ${s.clase})`}>
          <Tabla
            filas={s.variantes}
            columnas={[
              { clave: "p", titulo: "Parámetro", celda: (v) => v.param },
              {
                clave: "n",
                titulo: "Nivel",
                numerica: true,
                celda: (v) => v.nivel,
              },
              {
                clave: "r",
                titulo: "Resultado",
                celda: (v) => (v.pasa ? "pasa" : `falla: ${v.primer_fallo ?? ""}`),
              },
              {
                clave: "s",
                titulo: "Sharpe fuera",
                numerica: true,
                celda: (v) => num(v.sharpe_fuera),
              },
            ]}
          />
        </Panel>
      )}
      {m && (
        <Panel titulo="Monte Carlo">
          <dl className="resultado-ficha">
            <Dato t="DD histórico" v={`${num(m.dd_historico_pct)} %`} />
            <Dato
              t="DD p95 simulado"
              v={`${num(m.dd_p95_pct)} % · ${m.aprueba_dd ? "pasa" : "no pasa"}`}
            />
            <Dato
              t="Riesgo de ruina"
              v={`${num(m.ruina_pct)} % · ${m.aprueba_ruina ? "pasa" : "no pasa"}`}
            />
            <Dato t="Probabilidad de pérdida" v={`${num(m.prob_perdida_pct)} %`} />
          </dl>
        </Panel>
      )}
      {!s && !m && <p className="paleta-nota">Estas capas no se evaluaron: la suite paró antes.</p>}
    </>
  );
}

function WalkForward({ informe }: { informe: Informe }) {
  const modos = Object.entries(informe.walkforward);
  if (!modos.length) return <p className="paleta-nota">El walk-forward no se evaluó.</p>;
  return (
    <>
      {modos.map(([modo, w]) => (
        <Panel key={modo} titulo={`Walk-forward (${modo})`}>
          <p className="cifras">
            WFE {num(w.wfe)} · ventanas rentables {num(w.pct_rentables, 0)} %
            {w.reducidas ? " · configuración reducida" : ""}
          </p>
          <Tabla
            filas={w.ventanas}
            columnas={[
              {
                clave: "k",
                titulo: "Ventana",
                numerica: true,
                celda: (v) => v.k,
              },
              {
                clave: "p",
                titulo: "Prueba",
                celda: (v) => `${v.prueba_desde.slice(0, 10)} a ${v.prueba_hasta.slice(0, 10)}`,
              },
              {
                clave: "si",
                titulo: "Sharpe dentro",
                numerica: true,
                celda: (v) => num(v.sharpe_dentro),
              },
              {
                clave: "so",
                titulo: "Sharpe fuera",
                numerica: true,
                celda: (v) => num(v.sharpe_fuera),
              },
              {
                clave: "n",
                titulo: "Neto fuera",
                numerica: true,
                celda: (v) => num(v.neto_fuera),
              },
            ]}
          />
        </Panel>
      ))}
    </>
  );
}

/** Panel del examen. Antes de abrir: el recuento de aperturas a la vista y confirmación
 * escribiendo el nombre de la estrategia (plan de la Fase 4, pregunta 12). Después, lo que midió
 * el holdout: es lo único posterior al corte que enseña una pantalla, y solo tras el examen. */
function PanelExamen({ carpeta, informe }: { carpeta: Carpeta; informe: Informe }) {
  const cliente = useQueryClient();
  const estado = useEstadoExamen(carpeta.carpeta);
  const hecho = tiene(carpeta, "examen.json");
  const examen = useFichero<Examen>(carpeta.carpeta, "examen.json", hecho);
  const [escrito, setEscrito] = useState("");
  const [trabajoId, setTrabajoId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const grafo = useFichero<{ id: string }>(carpeta.carpeta, "estrategia.json");
  const esperado = nombreParaConfirmar(grafo.data?.id, carpeta.manifiesto?.estrategia.ruta ?? "");

  const trabajo = useQuery({
    queryKey: ["examen-trabajo", trabajoId],
    enabled: !!trabajoId,
    refetchInterval: (q) =>
      q.state.data && ESTADOS_FINALES.includes(q.state.data.estado) ? false : 1500,
    queryFn: async () => {
      const r = await fetch(`/api/trabajos/${trabajoId}`);
      if (!r.ok) throw new Error(`la API respondió ${r.status}`);
      const t = (await r.json()) as Trabajo;
      if (t.estado === "hecho") {
        await cliente.invalidateQueries({
          queryKey: ["resultado", carpeta.carpeta],
        });
        await cliente.invalidateQueries({
          queryKey: ["fichero", carpeta.carpeta],
        });
        await cliente.invalidateQueries({
          queryKey: ["examen", carpeta.carpeta],
        });
      }
      return t;
    },
  });

  const lanzar = async () => {
    setError(null);
    try {
      const t = await api.lanzar({
        tipo: "examen",
        opciones: { validacion: carpeta.carpeta },
      });
      setTrabajoId(t.id);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  };

  if (hecho) {
    if (!examen.data) return <Panel titulo="Examen">Cargando el examen…</Panel>;
    const ex = examen.data;
    return (
      <>
        <Panel titulo="Veredicto final">
          <p>
            <InsigniaVeredicto veredicto={ex.veredicto} />{" "}
            <span className="cifras">
              apertura {ex.aperturas_del_activo} del holdout de {informe.simbolo}
            </span>
          </p>
          <p>{ex.explicacion}</p>
          {ex.gastado && (
            <Aviso nivel="advertencia" titulo="Holdout gastado">
              Este activo ya ha abierto su holdout {ex.aperturas_del_activo} veces: deja de ser un
              dato fresco.
            </Aviso>
          )}
        </Panel>
        <Panel titulo="Criterios del examen">
          <Tabla filas={ex.criterios} columnas={COLUMNAS_CAPA} />
        </Panel>
        <Panel titulo="Lo que midió el holdout">
          <Tabla
            filas={[ex.holdout]}
            columnas={columnasTramo<Tramo>(
              (t) => t,
              [
                {
                  clave: "p",
                  titulo: "Periodo",
                  celda: (t) => `${fecha(t.desde)} a ${fecha(t.hasta)}`,
                },
              ],
            )}
          />
        </Panel>
      </>
    );
  }

  if (informe.veredicto === "rechazado") {
    return (
      <Panel titulo="Examen">
        <p>
          El preveredicto es <InsigniaVeredicto veredicto="rechazado" />: el holdout no se abre.
          Gastarlo en una estrategia ya rechazada solo lo quemaría para las demás (ADR-0003).
        </p>
      </Panel>
    );
  }

  const t = trabajo.data;
  const enMarcha =
    !!trabajoId && !(t && ESTADOS_FINALES.includes(t.estado) && t.estado !== "hecho");
  return (
    <Panel titulo="Examen: abrir el holdout">
      <Aviso nivel="advertencia" titulo="El holdout se abre una sola vez">
        Desde {informe.corte_holdout.slice(0, 10)} hasta el final. Cada apertura se registra por
        estrategia y por activo, y no se puede deshacer.
      </Aviso>
      <p className="cifras">
        {estado.data
          ? `Aperturas previas del holdout de ${estado.data.simbolo}: ${estado.data.aperturas}` +
            (estado.data.gastado
              ? ` (gastado: desde ${estado.data.minimo_gastado} deja de ser fresco)`
              : "")
          : "Consultando las aperturas del activo…"}
      </p>
      {estado.data && estado.data.lista.length > 0 && (
        <ul className="examen-aperturas">
          {estado.data.lista.map((a, i) => (
            <li key={i} className="cifras">
              {a.creada.slice(0, 10)} · estrategia {a.hash_logica.slice(0, 10)} · {a.timeframe}
              {a.veredicto ? ` · ${a.veredicto}` : " · sin veredicto"}
            </li>
          ))}
        </ul>
      )}
      <label className="examen-confirmar">
        Para confirmar, escribe el nombre de la estrategia: <b className="cifras">{esperado}</b>
        <input
          type="text"
          value={escrito}
          onChange={(e) => setEscrito(e.target.value)}
          disabled={enMarcha}
          autoComplete="off"
          spellCheck={false}
        />
      </label>
      <button
        type="button"
        className="herramienta"
        disabled={!confirmaExamen(escrito, esperado) || !estado.data || enMarcha}
        onClick={() => void lanzar()}
      >
        Abrir el holdout
      </button>
      {enMarcha && <p role="status">Examen en marcha{t?.avance ? `: ${t.avance.etapa}` : "…"}</p>}
      {t?.estado === "fallido" && <Aviso nivel="error">{t.error ?? "El examen falló."}</Aviso>}
      {error && <Aviso nivel="error">{error}</Aviso>}
    </Panel>
  );
}

/** Pantalla de validación y examen: veredicto con sus motivos, las capas con su estado y el
 * detalle de cada una. El holdout no se dibuja hasta que se examina. */
export function PantallaValidacion({ carpeta }: { carpeta: Carpeta }) {
  const informe = useFichero<Informe>(
    carpeta.carpeta,
    "informe.json",
    tiene(carpeta, "informe.json"),
  );
  if (informe.isError) return <Aviso nivel="error">No se puede leer informe.json.</Aviso>;
  if (!informe.data) return <p>Cargando la validación…</p>;
  const inf = informe.data;
  const examinado = tiene(carpeta, "examen.json");
  return (
    <>
      <Panel titulo={`${inf.simbolo} ${inf.tf}`}>
        <p>
          <InsigniaVeredicto veredicto={inf.veredicto} />
          {!examinado && (
            <span className="cifras"> preveredicto: el holdout aún no se ha abierto</span>
          )}
        </p>
        <p>{inf.explicacion}</p>
        {inf.motivos.length > 0 && (
          <ul>
            {inf.motivos.map((m) => (
              <li key={m}>{m}</li>
            ))}
          </ul>
        )}
        <p className="editor-pie-aviso">{inf.aviso}</p>
      </Panel>
      <Pestanas
        pestanas={[
          {
            id: "capas",
            titulo: "Capas",
            contenido: (
              <>
                <Panel titulo="Las capas">
                  <Tabla filas={inf.capas} columnas={COLUMNAS_CAPA} />
                </Panel>
                <Panel titulo="Embudo">
                  <Tabla
                    filas={inf.embudo}
                    columnas={COLUMNAS_CAPA}
                    vacio="El embudo no se evaluó."
                  />
                </Panel>
                <Panel titulo="Tramos">
                  <TablaTramos informe={inf} />
                </Panel>
              </>
            ),
          },
          {
            id: "wf",
            titulo: "Walk-forward",
            contenido: <WalkForward informe={inf} />,
          },
          {
            id: "sig",
            titulo: "Significación",
            contenido: <Significacion informe={inf} />,
          },
          {
            id: "rob",
            titulo: "Robustez",
            contenido: <Robustez informe={inf} />,
          },
          {
            id: "examen",
            titulo: "Examen",
            contenido: <PanelExamen carpeta={carpeta} informe={inf} />,
          },
        ]}
        inicial={examinado ? "examen" : "capas"}
      />
    </>
  );
}
