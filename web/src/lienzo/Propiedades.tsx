import { useState, type CSSProperties, type KeyboardEvent } from "react";
import { Aviso, ETIQUETA_TIPO, TarjetaOrden } from "../diseno";
import { nombreCorto, type Catalogo } from "./catalogo";
import {
  cambiarGrupo,
  desagrupar,
  desconectar,
  ErrorEdicion,
  fijarNota,
  fijarParam,
  grupos,
  plegar,
  renombrar,
  resolver,
} from "./edicion";
import { esFuente, esGrupo, grupoDeVista, idVista, nodoDeVista } from "./flujo";
import {
  esNumerico,
  TIMEFRAMES,
  type EspecParam,
  type ErrorGrafo,
  type Grafo,
  type NodoGrafo,
  type Param,
  type ParamNumerico,
  type ParamOpcion,
  type Timeframe,
  type TipoNodo,
} from "./modelo";
import { datosOrden } from "./orden";

interface Props {
  grafo: Grafo;
  catalogo: Catalogo;
  /** Id de la vista del nodo elegido; null: las propiedades del grafo. */
  elegido: string | null;
  errores: ErrorGrafo[];
  soloLectura: boolean;
  onCambiar: (grafo: Grafo) => void;
  onElegir: (idVista: string | null) => void;
}

/** Un texto que se confirma al salir del campo o con Intro, no en cada tecla: así cada valor es
 * un solo paso de deshacer. Escape devuelve el valor de antes. */
function CampoTexto({
  valor,
  onConfirmar,
  etiqueta,
  tipo = "text",
  paso,
  desactivado,
  multilinea,
}: {
  valor: string;
  onConfirmar: (texto: string) => boolean | void;
  etiqueta: string;
  tipo?: "text" | "number";
  paso?: string;
  desactivado?: boolean;
  multilinea?: boolean;
}) {
  const [texto, setTexto] = useState(valor);
  const [previo, setPrevio] = useState(valor);
  if (valor !== previo) {
    // El valor cambió fuera (deshacer, otro nodo): se ajusta en el render, sin efecto.
    setPrevio(valor);
    setTexto(valor);
  }
  const confirmar = () => {
    if (texto === valor) return;
    if (onConfirmar(texto) === false) setTexto(valor);
  };
  const tecla = (e: KeyboardEvent) => {
    if (e.key === "Enter" && !multilinea) (e.target as HTMLElement).blur();
    if (e.key === "Escape") {
      setTexto(valor);
      (e.target as HTMLElement).blur();
    }
  };
  const comun = {
    "aria-label": etiqueta,
    value: texto,
    disabled: desactivado,
    onBlur: confirmar,
    onKeyDown: tecla,
    className: "prop-campo",
  };
  return multilinea ? (
    <textarea {...comun} rows={3} onChange={(e) => setTexto(e.target.value)} />
  ) : (
    <input {...comun} type={tipo} step={paso} onChange={(e) => setTexto(e.target.value)} />
  );
}

function numero(texto: string, entero: boolean): number | null {
  if (texto.trim() === "") return null;
  const v = Number(texto);
  if (!Number.isFinite(v) || (entero && !Number.isInteger(v))) return null;
  return v;
}

function EditorNumerico({
  nombre,
  espec,
  param,
  soloLectura,
  onCambiar,
}: {
  nombre: string;
  espec: EspecParam;
  param: ParamNumerico;
  soloLectura: boolean;
  onCambiar: (p: ParamNumerico) => void;
}) {
  const entero = espec.tipo === "int";
  const campo = (clave: "valor" | "min" | "max" | "paso", etiqueta: string) => (
    <label className="prop-sub">
      <span>{etiqueta}</span>
      <CampoTexto
        etiqueta={`${nombre}: ${etiqueta}`}
        tipo="number"
        paso={entero ? "1" : "any"}
        valor={param[clave] === undefined || param[clave] === null ? "" : String(param[clave])}
        desactivado={soloLectura}
        onConfirmar={(t) => {
          const v = numero(t, entero && clave !== "paso");
          if (v === null && clave === "valor") return false;
          onCambiar({ ...param, [clave]: v });
        }}
      />
    </label>
  );
  const alternar = (optimizable: boolean) => {
    if (!optimizable) {
      onCambiar({ valor: param.valor });
      return;
    }
    const min = param.min ?? espec.min ?? param.valor;
    const max = param.max ?? espec.max ?? param.valor * 2;
    const paso = param.paso ?? (entero ? 1 : Math.max((max - min) / 10, 1e-6));
    onCambiar({ ...param, min, max, paso, optimizable: true });
  };
  return (
    <>
      {campo("valor", "Valor")}
      <label className="prop-check">
        <input
          type="checkbox"
          checked={param.optimizable ?? false}
          disabled={soloLectura}
          onChange={(e) => alternar(e.target.checked)}
        />
        Optimizable
      </label>
      {param.optimizable && (
        <div className="prop-rango">
          {campo("min", "Mín.")}
          {campo("max", "Máx.")}
          {campo("paso", "Paso")}
        </div>
      )}
    </>
  );
}

function EditorOpcion({
  nombre,
  espec,
  param,
  soloLectura,
  onCambiar,
}: {
  nombre: string;
  espec: EspecParam;
  param: ParamOpcion;
  soloLectura: boolean;
  onCambiar: (p: ParamOpcion) => void;
}) {
  const opciones = espec.opciones ?? [];
  const candidatos = param.candidatos ?? [];
  const alternarCandidato = (o: string, si: boolean) => {
    const nuevos = si ? [...candidatos, o] : candidatos.filter((c) => c !== o);
    onCambiar({ ...param, candidatos: opciones.filter((x) => nuevos.includes(x)) });
  };
  return (
    <>
      <select
        className="prop-campo"
        aria-label={`${nombre}: valor`}
        value={param.valor}
        disabled={soloLectura}
        onChange={(e) => onCambiar({ ...param, valor: e.target.value })}
      >
        {!opciones.includes(param.valor) && <option value={param.valor}>{param.valor}</option>}
        {opciones.map((o) => (
          <option key={o} value={o}>
            {o}
          </option>
        ))}
      </select>
      <label className="prop-check">
        <input
          type="checkbox"
          checked={param.optimizable ?? false}
          disabled={soloLectura}
          onChange={(e) =>
            onCambiar(
              e.target.checked
                ? { ...param, optimizable: true, candidatos: [...opciones] }
                : { valor: param.valor },
            )
          }
        />
        Optimizable
      </label>
      {param.optimizable && (
        <fieldset className="prop-candidatos">
          <legend>Candidatos</legend>
          {opciones.map((o) => (
            <label key={o} className="prop-check">
              <input
                type="checkbox"
                checked={candidatos.includes(o)}
                disabled={soloLectura}
                onChange={(e) => alternarCandidato(o, e.target.checked)}
              />
              {o}
            </label>
          ))}
        </fieldset>
      )}
    </>
  );
}

function Parametro({
  nodo,
  nombre,
  espec,
  soloLectura,
  onCambiar,
}: {
  nodo: NodoGrafo;
  nombre: string;
  espec: EspecParam;
  soloLectura: boolean;
  onCambiar: (p: Param | undefined) => void;
}) {
  const propio = nodo.params?.[nombre];
  const porDefecto = espec.por_defecto;
  const param: Param =
    propio ??
    (espec.tipo === "opcion"
      ? { valor: String(porDefecto ?? "") }
      : { valor: Number(porDefecto ?? 0) });
  const rango =
    espec.tipo !== "opcion" && (espec.min != null || espec.max != null)
      ? `Rango del catálogo: ${espec.min ?? "−∞"} a ${espec.max ?? "∞"}`
      : "";
  return (
    <div className="prop-param">
      <div className="prop-param-cabecera">
        <span className="prop-param-nombre">{nombre}</span>
        <span className="prop-param-tipo">{espec.tipo}</span>
        {!propio && <span className="prop-param-defecto">del catálogo</span>}
      </div>
      {esNumerico(param) ? (
        <EditorNumerico
          nombre={nombre}
          espec={espec}
          param={param}
          soloLectura={soloLectura}
          onCambiar={onCambiar}
        />
      ) : (
        <EditorOpcion
          nombre={nombre}
          espec={espec}
          param={param}
          soloLectura={soloLectura}
          onCambiar={onCambiar}
        />
      )}
      {(espec.descripcion || rango) && (
        <p className="prop-ayuda">{[espec.descripcion, rango].filter(Boolean).join(" ")}</p>
      )}
    </div>
  );
}

function Errores({
  errores,
  onElegir,
}: {
  errores: ErrorGrafo[];
  onElegir?: (id: string) => void;
}) {
  if (!errores.length) return null;
  return (
    <Aviso nivel="error" titulo={`${errores.length} ${errores.length === 1 ? "error" : "errores"}`}>
      <ul className="prop-errores">
        {errores.map((e, i) => (
          <li key={i}>
            <b>{e.codigo}</b>{" "}
            {onElegir && e.nodo ? (
              <button
                type="button"
                className="prop-enlace-error"
                onClick={() => onElegir(e.nodo ?? "")}
              >
                {e.nodo}
              </button>
            ) : null}{" "}
            {e.mensaje}
          </li>
        ))}
      </ul>
    </Aviso>
  );
}

function PropiedadesGrafo({ grafo, errores, soloLectura, onCambiar, onElegir }: Props) {
  const fijar = (campo: keyof Grafo, valor: string | null) => {
    const g = { ...grafo, [campo]: valor };
    if (valor === null || valor === "") delete (g as Record<string, unknown>)[campo];
    onCambiar(g as Grafo);
  };
  return (
    <>
      <h3 className="prop-titulo">Estrategia</h3>
      <label className="prop-fila">
        <span>Nombre</span>
        <CampoTexto
          etiqueta="Nombre de la estrategia"
          valor={grafo.nombre}
          desactivado={soloLectura}
          onConfirmar={(t) => (t.trim() ? fijar("nombre", t) : false)}
        />
      </label>
      <label className="prop-fila">
        <span>Id</span>
        <CampoTexto
          etiqueta="Id del grafo"
          valor={grafo.id}
          desactivado={soloLectura}
          onConfirmar={(t) => fijar("id", t)}
        />
      </label>
      <label className="prop-fila">
        <span>Símbolo por defecto</span>
        <CampoTexto
          etiqueta="Símbolo por defecto"
          valor={grafo.simbolo_por_defecto ?? ""}
          desactivado={soloLectura}
          onConfirmar={(t) => fijar("simbolo_por_defecto", t.trim().toUpperCase() || null)}
        />
      </label>
      <label className="prop-fila">
        <span>Timeframe</span>
        <select
          className="prop-campo"
          aria-label="Timeframe"
          value={grafo.timeframe}
          disabled={soloLectura}
          onChange={(e) => onCambiar({ ...grafo, timeframe: e.target.value as Timeframe })}
        >
          {TIMEFRAMES.map((t) => (
            <option key={t}>{t}</option>
          ))}
        </select>
      </label>
      <label className="prop-fila">
        <span>Excepción sin stop</span>
        <CampoTexto
          etiqueta="Justificación para operar sin stop"
          valor={grafo.excepcion_sin_stop ?? ""}
          desactivado={soloLectura}
          multilinea
          onConfirmar={(t) => fijar("excepcion_sin_stop", t.trim() || null)}
        />
      </label>
      <p className="prop-ayuda">
        {grafo.nodos.length} nodos. Elige un nodo para ver sus parámetros.
      </p>
      <Errores errores={errores} onElegir={onElegir} />
    </>
  );
}

function Entradas({
  grafo,
  catalogo,
  nodo,
  tn,
  soloLectura,
  onCambiar,
  onElegir,
}: {
  grafo: Grafo;
  catalogo: Catalogo;
  nodo: NodoGrafo;
  tn: TipoNodo;
  soloLectura: boolean;
  onCambiar: (g: Grafo) => void;
  onElegir: (id: string) => void;
}) {
  const entradas = catalogo.entradas(tn);
  if (!entradas.length) return null;
  return (
    <section>
      <h4 className="prop-subtitulo">Entradas</h4>
      <ul className="prop-entradas">
        {entradas.map((e) => {
          const ref = nodo.entradas?.[e.nombre];
          const o = ref ? resolver(ref, grafo, catalogo) : null;
          return (
            <li key={e.nombre} className="prop-entrada">
              <span
                className="puerto puerto-conectado"
                style={{ "--color-puerto": `var(--puerto-${e.tipo})` } as CSSProperties}
              />
              <span className="prop-entrada-nombre">
                {e.nombre}
                {e.opcional && <small> (opcional)</small>}
              </span>
              <span className="prop-entrada-tipo">{ETIQUETA_TIPO[e.tipo]}</span>
              {ref ? (
                <>
                  <button
                    type="button"
                    className="prop-enlace"
                    onClick={() => o && onElegir(idVista(o.nodo, o.fuente))}
                    title={o ? undefined : "Referencia rota"}
                  >
                    {ref}
                  </button>
                  {!soloLectura && (
                    <button
                      type="button"
                      className="prop-quitar"
                      aria-label={`Desconectar ${e.nombre}`}
                      onClick={() => onCambiar(desconectar(grafo, nodo.id, e.nombre))}
                    >
                      ×
                    </button>
                  )}
                </>
              ) : (
                <span className="prop-sin-cable">
                  {e.opcional ? "sin cable" : "falta el cable"}
                </span>
              )}
            </li>
          );
        })}
      </ul>
    </section>
  );
}

/** Panel de propiedades: el grafo, una fuente o un nodo, con sus parámetros del catálogo. */
export function Propiedades(props: Props) {
  const { grafo, catalogo, elegido, errores, soloLectura, onCambiar, onElegir } = props;
  const [errorId, setErrorId] = useState<string | null>(null); // el editor la monta por nodo

  if (elegido === null) {
    // Todos los errores del grafo: los de cada nodo llevan a su nodo.
    return <PropiedadesGrafo {...props} />;
  }
  if (esGrupo(elegido)) {
    const g = grupos(grafo).find((x) => x.id === grupoDeVista(elegido));
    if (!g) return null;
    return (
      <>
        <h3 className="prop-titulo">{g.nombre}</h3>
        <p className="prop-tipo">macro-nodo del lienzo</p>
        <label className="prop-campo-etiqueta">
          Nombre
          <input
            className="prop-campo"
            defaultValue={g.nombre}
            readOnly={soloLectura}
            onBlur={(e) => {
              const v = e.target.value.trim();
              if (v && v !== g.nombre) onCambiar(cambiarGrupo(grafo, g.id, { nombre: v }));
            }}
          />
        </label>
        <p className="prop-ayuda">
          Solo es vista: el grafo sigue plano y el motor y el EA calculan lo mismo (ADR-0039).
        </p>
        <ul className="prop-entradas">
          {g.nodos.map((n) => (
            <li key={n} className="prop-entrada">
              <button type="button" className="prop-enlace" onClick={() => onElegir(n)}>
                {n}
              </button>
            </li>
          ))}
        </ul>
        {!soloLectura && (
          <div className="prop-acciones">
            <button
              type="button"
              className="herramienta"
              onClick={() => onCambiar(plegar(grafo, g.id, !g.plegado))}
            >
              {g.plegado ? "Desplegar" : "Plegar"}
            </button>
            <button
              type="button"
              className="herramienta"
              onClick={() => {
                onCambiar(desagrupar(grafo, g.id));
                onElegir(null);
              }}
            >
              Deshacer el grupo
            </button>
          </div>
        )}
      </>
    );
  }
  if (esFuente(elegido)) {
    const nombre = nodoDeVista(elegido);
    const tn = catalogo.fuente(nombre);
    return (
      <>
        <h3 className="prop-titulo">{nombre}</h3>
        <p className="prop-tipo">fuente de sistema</p>
        <p className="prop-ayuda">{tn?.descripcion}</p>
        <ul className="prop-entradas">
          {Object.entries(tn?.salidas ?? {}).map(([s, t]) => (
            <li key={s} className="prop-entrada">
              <span className="prop-entrada-nombre">
                {nombre}.{s}
              </span>
              <span className="prop-entrada-tipo">{ETIQUETA_TIPO[t]}</span>
            </li>
          ))}
        </ul>
      </>
    );
  }
  const nodo = grafo.nodos.find((n) => n.id === elegido);
  const tn = nodo && catalogo.buscar(nodo.tipo);
  if (!nodo) return null;
  const propios = errores.filter((e) => e.nodo === nodo.id);
  const orden = datosOrden(grafo, catalogo, nodo.id, errores);
  const sobrantes = Object.keys(nodo.params ?? {}).filter((k) => !tn?.params[k]);
  return (
    <>
      <label className="prop-fila">
        <span>Id</span>
        <CampoTexto
          etiqueta="Id del nodo"
          valor={nodo.id}
          desactivado={soloLectura}
          onConfirmar={(t) => {
            try {
              onCambiar(renombrar(grafo, nodo.id, t.trim(), catalogo));
              onElegir(t.trim());
              setErrorId(null);
            } catch (e) {
              if (!(e instanceof ErrorEdicion)) throw e;
              setErrorId(e.message);
              return false;
            }
          }}
        />
      </label>
      {errorId && <p className="prop-error">{errorId}</p>}
      <p className="prop-tipo">
        {nodo.tipo}
        {tn && !tn.exportable && <span className="paleta-marca">sin MQL</span>}
      </p>
      {tn && <p className="prop-ayuda">{tn.descripcion}</p>}
      <Errores errores={propios} />
      {orden && <TarjetaOrden {...orden} />}
      {tn &&
        Object.entries(tn.params).map(([nombre, espec]) => (
          <Parametro
            key={nombre}
            nodo={nodo}
            nombre={nombre}
            espec={espec}
            soloLectura={soloLectura}
            onCambiar={(p) => onCambiar(fijarParam(grafo, nodo.id, nombre, p))}
          />
        ))}
      {sobrantes.map((k) => (
        <p key={k} className="prop-error">
          {k}: el catálogo no tiene este parámetro en {nombreCorto(nodo.tipo)}.
          {!soloLectura && (
            <button
              type="button"
              className="prop-enlace"
              onClick={() => onCambiar(fijarParam(grafo, nodo.id, k, undefined))}
            >
              Quitarlo
            </button>
          )}
        </p>
      ))}
      {tn && (
        <Entradas
          grafo={grafo}
          catalogo={catalogo}
          nodo={nodo}
          tn={tn}
          soloLectura={soloLectura}
          onCambiar={onCambiar}
          onElegir={onElegir}
        />
      )}
      <label className="prop-fila">
        <span>Nota</span>
        <CampoTexto
          etiqueta="Nota del nodo"
          valor={nodo.nota ?? ""}
          desactivado={soloLectura}
          multilinea
          onConfirmar={(t) => onCambiar(fijarNota(grafo, nodo.id, t))}
        />
      </label>
      <p className="prop-ayuda">La nota no cambia el hash de lógica del grafo.</p>
    </>
  );
}
