import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Aviso, Panel } from "../diseno";
import { gestion } from "../gestion/api";
import { Navegacion, Pie } from "../gestion/Navegacion";
import "../gestion/gestion.css";
import { api } from "../lienzo/api";
import {
  apiVivo,
  curvaAcumulada,
  esCripto,
  estadoSesion,
  NOMBRE_COLOR,
  seReanuda,
  type Color,
  type SesionPapel,
  type Vigilancia,
} from "./operacion";
import "./operacion.css";

const REFRESCO_MS = 15_000;

function cifra(x: number | null | undefined, d = 2): string {
  return x === null || x === undefined || !Number.isFinite(x) ? "—" : x.toFixed(d);
}

function Semaforo({ color }: { color: Color | null | undefined }) {
  const c = color ?? "sin_datos";
  return (
    <span className={`semaforo semaforo-${c}`} title="Forja propone el color; no cambia nada">
      {NOMBRE_COLOR[c]}
    </span>
  );
}

/** Una curva pequeña en SVG: la equity o el beneficio acumulado. */
function Curva({ valores, etiqueta }: { valores: number[]; etiqueta: string }) {
  if (valores.length < 2) return <p className="gestion-suave">Aún no hay curva.</p>;
  const min = Math.min(...valores);
  const max = Math.max(...valores);
  const alto = max - min || 1;
  const puntos = valores
    .map((v, i) => `${(i / (valores.length - 1)) * 100},${40 - ((v - min) / alto) * 38 - 1}`)
    .join(" ");
  return (
    <svg className="operacion-curva" viewBox="0 0 100 40" preserveAspectRatio="none" role="img"
      aria-label={etiqueta}>
      <polyline points={puntos} fill="none" stroke="var(--azul)" strokeWidth="0.6"
        vectorEffect="non-scaling-stroke" />
    </svg>
  );
}

function DetalleSesion({ id }: { id: string }) {
  const s = useQuery({
    queryKey: ["vivo-sesion", id],
    queryFn: () => apiVivo.sesion(id),
    refetchInterval: REFRESCO_MS,
  });
  const e = s.data?.estado;
  if (!s.data) return null;
  if (!e) return <p className="gestion-suave">Esperando la primera barra cerrada.</p>;
  const d = e.deriva;
  return (
    <div className="operacion-detalle">
      <dl className="replay-metricas">
        <div>
          <dt>Balance</dt>
          <dd>{cifra(e.balance)}</dd>
        </div>
        <div>
          <dt>Equity</dt>
          <dd>{cifra(e.equity)}</dd>
        </div>
        <div>
          <dt>Operaciones cerradas</dt>
          <dd>{e.operaciones ?? 0}</dd>
        </div>
        <div>
          <dt>Semáforo</dt>
          <dd>
            <Semaforo color={e.color} />
          </dd>
        </div>
      </dl>
      <p>{e.propuesta}</p>
      {d?.banda && (
        <p className="gestion-suave">
          Tras {d.operaciones} operaciones: {cifra(d.acumulado)} frente a la banda del abanico
          (5 % {cifra(d.banda[0])}, mediana {cifra(d.banda[2])}, 95 % {cifra(d.banda[4])}).{" "}
          {d.motivos.join(" ")}
        </p>
      )}
      {!s.data.validacion && (
        <p className="gestion-suave">
          Sin validación enlazada: no hay abanico con que medir la deriva.
        </p>
      )}
      <Curva valores={(e.equity_curva ?? []).map((x) => x[1])} etiqueta="Equity del papel" />
      <h4 className="gestion-subtitulo">Abiertas</h4>
      {(e.abiertas ?? []).length === 0 ? (
        <p className="gestion-suave">Ninguna.</p>
      ) : (
        <ul className="replay-lista">
          {(e.abiertas ?? []).map((o, i) => (
            <li key={i}>
              {o.direccion > 0 ? "Compra" : "Venta"} {o.lotes} desde{" "}
              {o.entrada.slice(0, 16).replace("T", " ")} a {cifra(o.precio_entrada, 2)} ·{" "}
              {cifra(o.neto)}
            </li>
          ))}
        </ul>
      )}
      {(e.cerradas ?? []).length > 0 && (
        <table className="replay-tabla">
          <thead>
            <tr>
              <th>Dirección</th>
              <th>Entrada</th>
              <th>Salida</th>
              <th>Motivo</th>
              <th>Neto</th>
            </tr>
          </thead>
          <tbody>
            {(e.cerradas ?? [])
              .slice(-50)
              .reverse()
              .map((o, i) => (
                <tr key={i}>
                  <td>{o.direccion > 0 ? "Compra" : "Venta"}</td>
                  <td>{o.entrada.slice(0, 16).replace("T", " ")}</td>
                  <td>{o.salida.slice(0, 16).replace("T", " ")}</td>
                  <td>{o.motivo}</td>
                  <td className={o.neto > 0 ? "gestion-ok" : "gestion-error"}>{cifra(o.neto)}</td>
                </tr>
              ))}
          </tbody>
        </table>
      )}
    </div>
  );
}

function NuevaSesion({ alCrear }: { alCrear: (id: string) => void }) {
  const proyectos = useQuery({ queryKey: ["resumen-proyectos"], queryFn: gestion.resumen });
  const simbolos = useQuery({ queryKey: ["simbolos"], queryFn: api.simbolos });
  const [clave, setClave] = useState("");
  const [simbolo, setSimbolo] = useState("BTCUSDT");
  const [capital, setCapital] = useState("10000");
  const [error, setError] = useState<string | null>(null);
  const estrategias = (proyectos.data ?? []).flatMap((p) =>
    p.estrategias
      .filter((e) => e.ultima_version)
      .map((e) => ({
        clave: `${e.id}:${e.ultima_version?.numero}`,
        nombre: `${p.nombre} / ${e.nombre}`,
        validacion: e.validacion?.carpeta ?? null,
      })),
  );
  const elegida = estrategias.find((e) => e.clave === clave);
  const cripto = Array.from(
    new Set(["BTCUSDT", "ETHUSDT", ...(simbolos.data ?? []).map((s) => s.simbolo).filter(esCripto)]),
  );

  async function crear() {
    if (!elegida) return;
    setError(null);
    const [estrategia, numero] = elegida.clave.split(":").map(Number);
    try {
      const r = await apiVivo.nueva({
        estrategia: estrategia as number,
        numero: numero as number,
        simbolo,
        capital: Number(capital) || 10_000,
        validacion: elegida.validacion,
      });
      alCrear(r.sesion);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  }

  return (
    <div>
      <div className="gestion-fila">
        <label className="gestion-campo">
          <span>Estrategia</span>
          <select className="prop-campo" value={clave} onChange={(e) => setClave(e.target.value)}>
            <option value="">Elige una estrategia</option>
            {estrategias.map((e) => (
              <option key={e.clave} value={e.clave}>
                {e.nombre}
              </option>
            ))}
          </select>
        </label>
        <label className="gestion-campo">
          <span>Símbolo (Binance)</span>
          <select className="prop-campo" value={simbolo} onChange={(e) => setSimbolo(e.target.value)}>
            {cripto.map((s) => (
              <option key={s}>{s}</option>
            ))}
          </select>
        </label>
        <label className="gestion-campo">
          <span>Capital</span>
          <input className="prop-campo" inputMode="decimal" value={capital}
            onChange={(e) => setCapital(e.target.value)} />
        </label>
        <button type="button" className="herramienta herramienta-principal" disabled={!elegida}
          onClick={() => void crear()}>
          Empezar el papel
        </button>
      </div>
      {elegida && (
        <p className="gestion-suave">
          {elegida.validacion
            ? `La deriva se mide con el abanico de ${elegida.validacion}.`
            : "Esta estrategia no tiene validación: el papel corre, pero sin abanico no hay deriva."}{" "}
          Empieza en la próxima barra cerrada, con klines públicas de Binance (sin cuenta).
        </p>
      )}
      {error && <Aviso nivel="error">{error}</Aviso>}
    </div>
  );
}

function FilaVigilancia({ v, alCambiar }: { v: Vigilancia; alCambiar: () => void }) {
  const [error, setError] = useState<string | null>(null);
  async function cambiar(parar: boolean) {
    setError(null);
    try {
      await (parar ? apiVivo.pararEa(v.ea_id) : apiVivo.reanudarEa(v.ea_id));
      alCambiar();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  }
  return (
    <div className="operacion-vigilancia">
      <div className="operacion-cabecera">
        <strong>
          {v.ea_id} · {v.simbolo}
        </strong>
        <Semaforo color={v.color} />
        {v.alerta && <span className="gestion-error">El EA se separa del motor</span>}
        <span className="gestion-suave">
          Coincidencia {cifra(v.coincidencia, 1)} % · hasta {(v.hasta ?? "").slice(0, 16)}
        </span>
        {v.parado === null ? (
          <span className="gestion-suave">Sin MT5 en este equipo</span>
        ) : v.parado ? (
          <button type="button" className="herramienta" onClick={() => void cambiar(false)}>
            Retirar el interruptor
          </button>
        ) : (
          <button type="button" className="herramienta operacion-parar"
            onClick={() => void cambiar(true)}>
            Parar el EA
          </button>
        )}
      </div>
      {v.propuesta && <p>{v.propuesta}</p>}
      <Curva valores={curvaAcumulada(v.netos_reales)} etiqueta={`Beneficio del EA ${v.ea_id}`} />
      {v.avisos.map((a, i) => (
        <p key={i} className="gestion-suave">
          {a}
        </p>
      ))}
      {error && <Aviso nivel="error">{error}</Aviso>}
    </div>
  );
}

/** `/operacion`: el papel, los EAs de la demo, el semáforo, el interruptor y las alertas. */
export function PaginaOperacion() {
  const cliente = useQueryClient();
  const sesiones = useQuery({
    queryKey: ["vivo-sesiones"],
    queryFn: apiVivo.sesiones,
    refetchInterval: REFRESCO_MS,
  });
  const vigilancias = useQuery({
    queryKey: ["vivo-vigilancias"],
    queryFn: apiVivo.vigilancias,
    refetchInterval: REFRESCO_MS,
  });
  const alertas = useQuery({
    queryKey: ["vivo-alertas"],
    queryFn: apiVivo.alertas,
    refetchInterval: REFRESCO_MS,
  });
  const [elegida, setElegida] = useState<string | null>(null);
  const refrescar = () => void cliente.invalidateQueries({ queryKey: ["vivo-sesiones"] });

  async function interruptor(s: SesionPapel) {
    if (seReanuda(s)) await apiVivo.reanudar(s.id);
    else await apiVivo.parar(s.id);
    refrescar();
    void cliente.invalidateQueries({ queryKey: ["vivo-sesion", s.id] });
    void cliente.invalidateQueries({ queryKey: ["vivo-alertas"] });
  }

  return (
    <div className="gestion operacion-pagina">
      <Navegacion titulo="Operación" />
      <Aviso nivel="info" titulo="Forja propone, tú decides">
        El semáforo propone un tamaño (verde: no se toca; amarillo: medio tamaño; rojo: a papel).
        Forja no cambia nada en ninguna cuenta: el interruptor solo para el papel o deja al EA la
        orden de parar.
      </Aviso>

      <Panel titulo="Paper trading">
        <NuevaSesion
          alCrear={(id) => {
            setElegida(id);
            refrescar();
          }}
        />
        {(sesiones.data ?? []).length === 0 ? (
          <p className="gestion-suave">Aún no hay sesiones de papel.</p>
        ) : (
          <ul className="operacion-sesiones">
            {(sesiones.data ?? []).map((s) => (
              <li key={s.id} className={elegida === s.id ? "operacion-elegida" : undefined}>
                <button type="button" className="operacion-sesion" onClick={() => setElegida(s.id)}>
                  <strong>{s.nombre}</strong> · {s.simbolo}
                  <span className="gestion-suave"> · {estadoSesion(s)}</span>
                  <span> · balance {cifra(s.estado?.balance)}</span>
                </button>
                <Semaforo color={s.estado?.color} />
                <button type="button" className={`herramienta${seReanuda(s) ? "" : " operacion-parar"}`}
                  onClick={() => void interruptor(s)}>
                  {seReanuda(s) ? "Reanudar" : "Parar"}
                </button>
              </li>
            ))}
          </ul>
        )}
        {elegida && <DetalleSesion id={elegida} />}
      </Panel>

      <Panel titulo="EAs en la cuenta demo">
        <p className="gestion-suave">
          Lo que hizo cada EA (su volcado, con ForjaVigilancia) frente a lo que esperaba el motor,
          con <code>forja vigilar --validacion</code>.
        </p>
        {(vigilancias.data ?? []).length === 0 ? (
          <p className="gestion-suave">Aún no hay ningún watchdog.</p>
        ) : (
          (vigilancias.data ?? []).map((v) => (
            <FilaVigilancia key={v.carpeta} v={v}
              alCambiar={() => void cliente.invalidateQueries({ queryKey: ["vivo-vigilancias"] })} />
          ))
        )}
      </Panel>

      <Panel titulo="Alertas">
        {(alertas.data ?? []).length === 0 ? (
          <p className="gestion-suave">Sin alertas.</p>
        ) : (
          <ul className="operacion-alertas">
            {(alertas.data ?? []).slice(0, 100).map((a, i) => (
              <li key={i} className={`operacion-alerta-${a.nivel}`}>
                <span className="gestion-suave">{a.momento.slice(0, 16).replace("T", " ")}</span>{" "}
                <strong>{a.origen}</strong> {a.texto}
              </li>
            ))}
          </ul>
        )}
      </Panel>
      <Pie />
    </div>
  );
}
