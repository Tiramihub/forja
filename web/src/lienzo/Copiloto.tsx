/** El panel del Copilot (plan de la fase 6, §4; ADR-0049): se le pide un cambio, una explicación
 * o el siguiente paso; la propuesta se ve en el lienzo como diferencia y se acepta por partes.
 * Aceptar es una edición más, con deshacer. */
import { useQuery } from "@tanstack/react-query";
import { useEffect, useMemo, useRef, useState } from "react";
import { Aviso } from "../diseno";
import { api, type FuncionCopiloto, type PropuestaCopiloto, type TurnoChat } from "./api";
import { documentoInforme, escapar, markdownSeguro, tablaGrafo } from "./informe";
import { VisorInforme } from "./VisorInforme";
import { colocarNuevos, describir, diferenciaCopiloto, type DiferenciaCopiloto } from "./diferenciaCopiloto";
import type { ErrorGrafo, Grafo } from "./modelo";

interface Aplicado {
  clave: string;
  grafo: Grafo | null;
  errores: ErrorGrafo[];
}

export interface VistaCopiloto extends DiferenciaCopiloto {
  grafo: Grafo;
}

interface Props {
  grafo: Grafo;
  soloLectura: boolean;
  /** La vista previa en el lienzo (null: el grafo de siempre). */
  onVista: (v: VistaCopiloto | null) => void;
  /** Acepta el grafo con las operaciones elegidas (una edición, con deshacer). */
  onAceptar: (grafo: Grafo) => void;
}

/** El prompt usa los últimos 12 turnos (`copiloto/contexto.py`): no se manda más. */
const TURNOS_ENVIADOS = 12;

const NOMBRE_FUNCION: Record<FuncionCopiloto, string> = {
  editar: "Cambiar",
  explicar: "Explicar",
  siguiente: "Siguiente paso",
  auditar: "Auditar",
  informe: "Informe",
};

const FUNCIONES: { id: Exclude<FuncionCopiloto, "informe">; nombre: string; ejemplo: string }[] = [
  { id: "editar", nombre: "Cambiar", ejemplo: "Añade un filtro: solo compras con el RSI de 14 bajo 70." },
  { id: "explicar", nombre: "Explicar", ejemplo: "¿Qué hace esta estrategia y cuándo entra?" },
  { id: "siguiente", nombre: "Siguiente paso", ejemplo: "¿Qué mejorarías ahora?" },
  { id: "auditar", nombre: "Auditar", ejemplo: "Opcional: en qué fijarse (riesgo, lógica…)." },
];

/** Lo poco de Markdown que usa el modelo: **negrita** y `código`. Sin HTML: elementos de React. */
export function TextoModelo({ texto }: { texto: string }) {
  const partes = texto.split(/(\*\*[^*]+\*\*|`[^`]+`)/g);
  return (
    <>
      {partes.map((p, i) =>
        p.startsWith("**") && p.endsWith("**") && p.length > 4 ? (
          <strong key={i}>{p.slice(2, -2)}</strong>
        ) : p.startsWith("`") && p.endsWith("`") && p.length > 2 ? (
          <code key={i}>{p.slice(1, -1)}</code>
        ) : (
          p
        ),
      )}
    </>
  );
}

export function Copiloto({ grafo, soloLectura, onVista, onAceptar }: Props) {
  const [funcion, setFuncion] = useState<FuncionCopiloto>("editar");
  const [mensaje, setMensaje] = useState("");
  const [pensando, setPensando] = useState(false);
  const [segundos, setSegundos] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const [recibida, setRecibida] = useState<{ p: PropuestaCopiloto; base: Grafo } | null>(null);
  const [elegidas, setElegidas] = useState<boolean[]>([]);
  const [aplicado, setAplicado] = useState<Aplicado | null>(null);
  // El Chat Ingeniero: la conversación sigue mientras el panel esté abierto.
  const [historial, setHistorial] = useState<TurnoChat[]>([]);
  const [redactando, setRedactando] = useState(false);
  const [informeHtml, setInformeHtml] = useState<string | null>(null);
  const peticion = useRef<AbortController | null>(null);
  // Si el grafo cambia por otro lado (deshacer, otra edición, aceptarla), la propuesta ya no vale.
  const vigente = recibida && recibida.base === grafo ? recibida : null;
  const propuesta = vigente?.p ?? null;
  const base = vigente?.base ?? null;
  const ops = useMemo(
    () => (propuesta ? propuesta.operaciones.filter((_, i) => elegidas[i]) : []),
    [propuesta, elegidas],
  );
  const clave = base && ops.length ? `${propuesta?.conversacion}:${elegidas.join()}` : null;
  const actual = aplicado && aplicado.clave === clave ? aplicado : null;
  const vista = actual?.grafo ?? null;
  const errores = actual?.errores ?? [];
  const estado = useQuery({
    queryKey: ["copiloto-estado"],
    queryFn: api.estadoCopiloto,
    staleTime: 60_000,
  });

  useEffect(() => {
    if (!pensando) return;
    const inicio = Date.now();
    const t = setInterval(() => setSegundos(Math.round((Date.now() - inicio) / 1000)), 1000);
    return () => clearInterval(t);
  }, [pensando]);

  // Con las operaciones elegidas, la API aplica y valida; el lienzo enseña el resultado.
  useEffect(() => {
    if (!clave || !base) return;
    const c = new AbortController();
    api
      .aplicarCopiloto(base, ops, c.signal)
      .then((r) =>
        setAplicado({ clave, grafo: r.grafo ? colocarNuevos(r.grafo) : null, errores: r.errores }),
      )
      .catch((e: unknown) => {
        if (!c.signal.aborted) setError(e instanceof Error ? e.message : String(e));
      });
    return () => c.abort();
  }, [clave, base, ops]);

  const diferencia = useMemo(
    () => (vista && base ? diferenciaCopiloto(base, vista) : null),
    [vista, base],
  );
  useEffect(() => {
    onVista(vista && diferencia ? { grafo: vista, ...diferencia } : null);
  }, [vista, diferencia, onVista]);
  useEffect(() => () => onVista(null), [onVista]); // al cerrar el panel, fuera la vista previa

  useEffect(() => () => peticion.current?.abort(), []);

  function descartar() {
    setRecibida(null);
    setElegidas([]);
    setAplicado(null);
  }

  async function pedir() {
    if (!mensaje.trim() && funcion !== "auditar") return;
    descartar();
    setError(null);
    setPensando(true);
    setSegundos(0);
    const c = new AbortController();
    peticion.current = c;
    const pedido = grafo; // si cambia mientras piensa, la propuesta se descarta
    try {
      const simbolo = pedido.simbolo_por_defecto ?? null;
      const recientes = historial.slice(-TURNOS_ENVIADOS);
      const p = await api.proponer(pedido, mensaje, funcion, c.signal, simbolo, recientes);
      setRecibida({ p, base: pedido });
      setElegidas(p.operaciones.map(() => true));
      const cambios = p.operaciones.length ? ` (propuso ${p.operaciones.length} cambios)` : "";
      setHistorial((h) => [
        ...h,
        { rol: "usuario", texto: mensaje.trim() || NOMBRE_FUNCION[funcion] },
        { rol: "copiloto", texto: `${p.explicacion}${cambios}` },
      ]);
      setMensaje("");
    } catch (e) {
      if (!c.signal.aborted) setError(e instanceof Error ? e.message : String(e));
    } finally {
      setPensando(false);
    }
  }

  async function informe() {
    setError(null);
    setRedactando(true);
    try {
      const recientes = historial.slice(-TURNOS_ENVIADOS);
      const p = await api.proponer(grafo, "", "informe", undefined, null, recientes);
      const conversacion = historial
        .map(
          (t) =>
            `<div class="turno"><span class="rol">${t.rol === "usuario" ? "Tú" : "Copilot"}:` +
            `</span>${markdownSeguro(t.texto)}</div>`,
        )
        .join("");
      const datos = [
        grafo.timeframe,
        grafo.simbolo_por_defecto,
        new Date().toISOString().slice(0, 10),
        `redactado por ${p.local ? "el modelo local" : "Claude Code"}`,
      ].filter(Boolean);
      const html = documentoInforme(`Informe de diseño · ${grafo.nombre}`, datos.join(" · "), [
        { titulo: "Diseño", html: markdownSeguro(p.explicacion) },
        { titulo: "Conversación", html: conversacion || `<p>${escapar("Sin conversación.")}</p>` },
        { titulo: "El grafo", html: tablaGrafo(grafo.nodos) },
      ]);
      setInformeHtml(html);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setRedactando(false);
    }
  }

  function aceptar() {
    if (!propuesta || !vista || errores.length) return;
    const indices = elegidas.flatMap((x, i) => (x ? [i] : []));
    void api
      .aceptarCopiloto(propuesta.conversacion, indices, vista)
      .catch(() => setError("Aplicado, pero no se pudo anotar en el registro lo aceptado."));
    const aceptado = vista;
    descartar();
    onAceptar(aceptado);
  }

  const motor = estado.data;
  const sinMotor = motor && !motor.claude_code.instalado && !motor.ollama.instalado;
  const elegidasN = elegidas.filter(Boolean).length;
  const quien = propuesta
    ? propuesta.local
      ? `Modelo local (${propuesta.modelo}), de reserva`
      : `Claude Code (${propuesta.modelo})`
    : null;

  return (
    <section className="copiloto" aria-label="Copilot">
      <h3 className="prop-titulo">Copilot</h3>
      <p className="prop-ayuda">
        Propone cambios sobre el grafo; nada llega al lienzo sin pasar la validación ni sin que
        lo aceptes.
        {motor &&
          (motor.claude_code.instalado
            ? ` Responde Claude Code; si no puede, el modelo local${motor.ollama.instalado ? "" : " (sin instalar)"}.`
            : motor.ollama.instalado
              ? " Sin Claude Code: responde el modelo local, bastante más flojo."
              : "")}
      </p>
      {sinMotor && (
        <Aviso nivel="advertencia">
          No hay Claude Code ni el modelo local ({motor.ollama.modelo}) en este PC.
        </Aviso>
      )}
      <div className="copiloto-funciones" role="radiogroup" aria-label="Qué pedir">
        {FUNCIONES.map((f) => (
          <button
            key={f.id}
            type="button"
            role="radio"
            aria-checked={funcion === f.id}
            className={`herramienta${funcion === f.id ? " herramienta-activa" : ""}`}
            onClick={() => setFuncion(f.id)}
          >
            {f.nombre}
          </button>
        ))}
      </div>
      <textarea
        className="prop-campo copiloto-mensaje"
        aria-label="Mensaje al Copilot"
        rows={4}
        placeholder={FUNCIONES.find((f) => f.id === funcion)?.ejemplo}
        value={mensaje}
        disabled={pensando}
        onChange={(e) => setMensaje(e.target.value)}
        onKeyDown={(e) => {
          if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) void pedir();
        }}
      />
      <div className="trabajos-botones">
        <button
          type="button"
          className="herramienta"
          disabled={
            pensando ||
            (!mensaje.trim() && funcion !== "auditar") ||
            (funcion === "editar" && soloLectura)
          }
          onClick={() => void pedir()}
        >
          {pensando ? `Pensando… ${segundos} s` : "Pedir"}
        </button>
        {pensando && (
          <button type="button" className="herramienta" onClick={() => peticion.current?.abort()}>
            Cancelar
          </button>
        )}
      </div>
      {error && <p className="prop-error">{error}</p>}
      {informeHtml && (
        <VisorInforme
          html={informeHtml}
          nombre={`Informe de diseño · ${grafo.nombre}`}
          onCerrar={() => setInformeHtml(null)}
        />
      )}
      {historial.length > 0 && (
        <div className="copiloto-chat">
          <div className="copiloto-chat-cabecera">
            <span className="prop-subtitulo">Chat Ingeniero · {historial.length / 2} turnos</span>
            <button
              type="button"
              className="herramienta"
              disabled={pensando || redactando}
              onClick={() => void informe()}
            >
              {redactando ? "Redactando…" : "Informe"}
            </button>
            <button
              type="button"
              className="herramienta"
              disabled={pensando || redactando}
              onClick={() => {
                setHistorial([]);
                descartar();
              }}
            >
              Nueva conversación
            </button>
          </div>
          <ol className="copiloto-turnos">
            {(propuesta ? historial.slice(0, -2) : historial).map((t, i) => (
              <li key={i} className={`copiloto-turno copiloto-turno-${t.rol}`}>
                <TextoModelo texto={t.texto.length > 400 ? `${t.texto.slice(0, 400)}…` : t.texto} />
              </li>
            ))}
          </ol>
        </div>
      )}
      {propuesta && (
        <div className="copiloto-propuesta">
          <p className="copiloto-quien">
            {quien} · {propuesta.segundos} s
            {propuesta.intentos > 1 ? ` · ${propuesta.intentos} intentos` : ""}
          </p>
          {propuesta.avisos.map((a) => (
            <Aviso key={a} nivel="advertencia">
              {a}
            </Aviso>
          ))}
          {propuesta.reglas && (
            <div className="copiloto-reglas">
              <h4 className="prop-subtitulo">Reglas fijas</h4>
              {propuesta.reglas.length ? (
                <ul>
                  {propuesta.reglas.map((r) => (
                    <li key={`${r.codigo}${r.nodo}${r.mensaje}`}>
                      <code>{r.codigo}</code>
                      {r.nodo ? ` [${r.nodo}]` : ""} {r.mensaje}
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="prop-ayuda">No encuentran nada.</p>
              )}
              <h4 className="prop-subtitulo">Opinión del modelo</h4>
              <p className="prop-ayuda">Es una opinión, no una prueba: lo que vale es el backtest.</p>
            </div>
          )}
          <p className="copiloto-explicacion">
            <TextoModelo texto={propuesta.explicacion} />
          </p>
          {propuesta.errores.length > 0 && (
            <div className="prop-errores">
              {propuesta.errores.map((e) => (
                <p key={e} className="prop-error">
                  {e}
                </p>
              ))}
            </div>
          )}
          {propuesta.operaciones.length > 0 && (
            <>
              <ul className="copiloto-operaciones">
                {propuesta.operaciones.map((op, i) => (
                  <li key={i}>
                    <label className="prop-check">
                      <input
                        type="checkbox"
                        checked={elegidas[i] ?? false}
                        onChange={(e) =>
                          setElegidas((x) => x.map((v, j) => (j === i ? e.target.checked : v)))
                        }
                      />
                      <span>
                        {describir(op)}
                        {op.motivo && <span className="prop-ayuda"> — {op.motivo}</span>}
                      </span>
                    </label>
                  </li>
                ))}
              </ul>
              {vista && (
                <p className="prop-ayuda">
                  En el lienzo: en verde lo nuevo, en ámbar lo que cambia
                  {diferencia?.borrados.length
                    ? `; se borra ${diferencia.borrados.join(", ")}`
                    : ""}
                  .
                </p>
              )}
              {errores.length > 0 && (
                <div className="prop-errores">
                  <p className="prop-ayuda">Con esas operaciones el grafo no valida:</p>
                  {errores.map((e) => (
                    <p key={`${e.codigo}${e.nodo}${e.mensaje}`} className="prop-error">
                      {e.codigo}
                      {e.nodo ? ` [${e.nodo}]` : ""} {e.mensaje}
                    </p>
                  ))}
                </div>
              )}
              <div className="trabajos-botones">
                <button
                  type="button"
                  className="herramienta"
                  disabled={soloLectura || !vista || errores.length > 0}
                  onClick={aceptar}
                >
                  Aceptar {elegidasN === propuesta.operaciones.length ? "todo" : `${elegidasN}`}
                </button>
                <button type="button" className="herramienta" onClick={descartar}>
                  Descartar
                </button>
              </div>
            </>
          )}
        </div>
      )}
    </section>
  );
}
