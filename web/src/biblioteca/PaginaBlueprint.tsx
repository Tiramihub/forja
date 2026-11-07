import { useQuery } from "@tanstack/react-query";
import { useState, type ReactNode } from "react";
import { Aviso } from "../diseno";
import { Navegacion, Pie } from "../gestion/Navegacion";
import { api, ErrorApi } from "../lienzo/api";
import { useDiferido } from "../lienzo/PanelSenales";
import { biblioteca, type Blueprint, type Dia, type Entrada } from "./api";
import { BLUEPRINT_INICIAL, cambiarModo, NOMBRE_FAMILIA, PASOS } from "./logica";
import { Usar } from "./Usar";
import "./biblioteca.css";

const TIMEFRAMES = ["M5", "M15", "M30", "H1", "H4", "D1"];
const DIAS: Dia[] = ["lunes", "martes", "miercoles", "jueves", "viernes"];

function Numero({
  titulo,
  valor,
  cambiar,
  paso = 1,
  vacio,
}: {
  titulo: string;
  valor: number | null;
  cambiar: (v: number | null) => void;
  paso?: number;
  vacio?: string;
}) {
  return (
    <label className="gestion-campo">
      <span>{titulo}</span>
      <input
        className="prop-campo cifras"
        type="number"
        step={paso}
        value={valor ?? ""}
        placeholder={vacio}
        onChange={(e) => cambiar(e.target.value === "" ? null : Number(e.target.value))}
      />
    </label>
  );
}

function Opciones<T extends string>({
  titulo,
  valor,
  opciones,
  cambiar,
}: {
  titulo: string;
  valor: T;
  opciones: [T, string][];
  cambiar: (v: T) => void;
}) {
  return (
    <label className="gestion-campo">
      <span>{titulo}</span>
      <select className="prop-campo" value={valor} onChange={(e) => cambiar(e.target.value as T)}>
        {opciones.map(([v, t]) => (
          <option key={v} value={v}>
            {t}
          </option>
        ))}
      </select>
    </label>
  );
}

function EditorEntrada({ e, cambiar }: { e: Entrada; cambiar: (e: Entrada) => void }) {
  const c = (x: Partial<Entrada>) => cambiar({ ...e, ...x });
  const n = (v: number | null, d: number) => v ?? d;
  return (
    <div className="gestion-fila">
      <Opciones
        titulo="Familia"
        valor={e.familia}
        opciones={Object.entries(NOMBRE_FAMILIA) as [Entrada["familia"], string][]}
        cambiar={(familia) => c({ familia })}
      />
      {e.familia === "cruce_medias" && (
        <>
          <Opciones
            titulo="Media"
            valor={e.media}
            opciones={[
              ["ema", "EMA"],
              ["sma", "SMA"],
              ["smma", "SMMA"],
              ["lwma", "LWMA"],
            ]}
            cambiar={(media) => c({ media })}
          />
          <Numero titulo="Rápida" valor={e.rapida} cambiar={(v) => c({ rapida: n(v, 10) })} />
          <Numero titulo="Lenta" valor={e.lenta} cambiar={(v) => c({ lenta: n(v, 30) })} />
        </>
      )}
      {e.familia === "ruptura_donchian" && (
        <Numero titulo="Barras" valor={e.barras} cambiar={(v) => c({ barras: n(v, 20) })} />
      )}
      {e.familia === "reversion_rsi_bollinger" && (
        <>
          <Numero titulo="RSI" valor={e.rsi} cambiar={(v) => c({ rsi: n(v, 14) })} />
          <Numero
            titulo="Sobreventa (sobrecompra = 100 − esto)"
            valor={e.extremo}
            cambiar={(v) => c({ extremo: n(v, 30) })}
          />
          <Numero titulo="Bandas" valor={e.bandas} cambiar={(v) => c({ bandas: n(v, 20) })} />
          <Numero
            titulo="Desviaciones"
            paso={0.1}
            valor={e.desviaciones}
            cambiar={(v) => c({ desviaciones: n(v, 2) })}
          />
        </>
      )}
      {e.familia === "supertrend" && (
        <>
          <Numero
            titulo="Periodo del ATR"
            valor={e.st_periodo}
            cambiar={(v) => c({ st_periodo: n(v, 10) })}
          />
          <Numero
            titulo="Multiplicador"
            paso={0.1}
            valor={e.st_multiplicador}
            cambiar={(v) => c({ st_multiplicador: n(v, 3) })}
          />
        </>
      )}
      {e.familia === "ruptura_sesion" && (
        <p className="gestion-suave">
          Órdenes stop en el máximo y el mínimo del día anterior, puestas al abrir el día y
          canceladas al cerrarlo.
        </p>
      )}
    </div>
  );
}

function Paso({ id, bp, c }: { id: string; bp: Blueprint; c: (x: Partial<Blueprint>) => void }) {
  const simbolos = useQuery({ queryKey: ["simbolos"], queryFn: api.simbolos, staleTime: 60_000 });
  const ex = bp.exclusiones;
  const cx = (x: Partial<Blueprint["exclusiones"]>) => c({ exclusiones: { ...ex, ...x } });
  const lados = (
    <Opciones
      titulo="Lados"
      valor={bp.lados}
      opciones={[
        ["ambos", "Largo y corto"],
        ["largo", "Solo largo"],
        ["corto", "Solo corto"],
      ]}
      cambiar={(lados) => c({ lados })}
    />
  );
  const paneles: Record<string, ReactNode> = {
    identidad: (
      <div className="gestion-fila">
        <label className="gestion-campo">
          <span>Nombre</span>
          <input
            className="prop-campo"
            value={bp.nombre}
            onChange={(e) => c({ nombre: e.target.value })}
          />
        </label>
        <label className="gestion-campo">
          <span>Símbolo</span>
          <input
            className="prop-campo"
            list="blueprint-simbolos"
            value={bp.simbolo}
            onChange={(e) => c({ simbolo: e.target.value.toUpperCase() })}
          />
          <datalist id="blueprint-simbolos">
            {(simbolos.data ?? [])
              .filter((s) => s.ficha)
              .map((s) => (
                <option key={s.simbolo} value={s.simbolo} />
              ))}
          </datalist>
        </label>
        <Opciones
          titulo="Timeframe"
          valor={bp.timeframe}
          opciones={TIMEFRAMES.map((t) => [t, t] as [string, string])}
          cambiar={(timeframe) => c({ timeframe })}
        />
      </div>
    ),
    entrada: <EditorEntrada e={bp.entrada} cambiar={(entrada) => c({ entrada })} />,
    lados: <div className="gestion-fila">{lados}</div>,
    frontera: (
      <div className="gestion-fila">
        {lados}
        <Numero
          titulo="Desde la hora (bróker)"
          valor={ex.desde_hora}
          cambiar={(v) => cx({ desde_hora: v ?? 0 })}
        />
        <Numero
          titulo="Hasta la hora"
          valor={ex.hasta_hora}
          cambiar={(v) => cx({ hasta_hora: v ?? 24 })}
        />
      </div>
    ),
    largo: <EditorEntrada e={bp.entrada} cambiar={(entrada) => c({ entrada })} />,
    corto: (
      <div>
        <label className="gestion-check">
          <input
            type="checkbox"
            checked={bp.corto !== null}
            onChange={(e) => c({ corto: e.target.checked ? { ...bp.entrada } : null })}
          />
          El lado corto entra con otra señal
        </label>
        {bp.corto && <EditorEntrada e={bp.corto} cambiar={(corto) => c({ corto })} />}
      </div>
    ),
    exclusiones: (
      <div className="gestion-fila">
        <fieldset className="blueprint-dias">
          <legend>Calendario: días que no opera</legend>
          {DIAS.map((d) => (
            <label key={d} className="gestion-check">
              <input
                type="checkbox"
                checked={ex.dias.includes(d)}
                onChange={(e) =>
                  cx({ dias: e.target.checked ? [...ex.dias, d] : ex.dias.filter((x) => x !== d) })
                }
              />
              {d}
            </label>
          ))}
        </fieldset>
        <Opciones
          titulo="Volatilidad (ATR frente a su media de 100)"
          valor={ex.volatilidad}
          opciones={[
            ["todas", "Opera siempre"],
            ["solo_alta", "Solo alta"],
            ["solo_baja", "Solo baja"],
          ]}
          cambiar={(volatilidad) => cx({ volatilidad })}
        />
        <Numero
          titulo="Tendencia: ADX mínimo"
          valor={ex.adx_minimo}
          vacio="sin filtro"
          cambiar={(adx_minimo) => cx({ adx_minimo })}
        />
        <p className="gestion-suave">El horario está en la frontera operativa.</p>
      </div>
    ),
    salidas: (
      <div className="gestion-fila">
        <Numero
          titulo="Stop (× ATR)"
          paso={0.1}
          valor={bp.stop_atr}
          cambiar={(v) => c({ stop_atr: v ?? 2 })}
        />
        <Numero
          titulo="Objetivo (× R)"
          paso={0.1}
          valor={bp.objetivo_r}
          vacio="sin objetivo"
          cambiar={(objetivo_r) => c({ objetivo_r })}
        />
        {bp.modo === "avanzado" && (
          <>
            <Numero
              titulo="Trailing (× ATR)"
              paso={0.1}
              valor={bp.trailing_atr}
              vacio="sin trailing"
              cambiar={(trailing_atr) => c({ trailing_atr })}
            />
            <Numero
              titulo="Breakeven (a × R)"
              paso={0.1}
              valor={bp.breakeven_r}
              vacio="sin breakeven"
              cambiar={(breakeven_r) => c({ breakeven_r })}
            />
          </>
        )}
      </div>
    ),
    tiempo: (
      <div className="gestion-fila">
        <Opciones
          titulo="Salida por tiempo"
          valor={bp.tiempo}
          opciones={[
            ["no", "No"],
            ["barras", "Tras N barras"],
            ["fin_dia", "Al acabar el día"],
          ]}
          cambiar={(tiempo) => c({ tiempo })}
        />
        {bp.tiempo === "barras" && (
          <Numero
            titulo="Barras"
            valor={bp.tiempo_barras}
            cambiar={(v) => c({ tiempo_barras: v ?? 24 })}
          />
        )}
        <label className="gestion-check">
          <input
            type="checkbox"
            checked={bp.cierre_viernes}
            onChange={(e) => c({ cierre_viernes: e.target.checked })}
          />
          Cerrar el viernes
        </label>
      </div>
    ),
    tamano: (
      <div className="gestion-fila">
        <Opciones
          titulo="Tamaño"
          valor={bp.riesgo}
          opciones={[
            ["porcentaje", "% del capital"],
            ["dinero", "Dinero fijo"],
            ["lote_fijo", "Lote fijo"],
          ]}
          cambiar={(riesgo) => c({ riesgo })}
        />
        <Numero
          titulo={
            bp.riesgo === "porcentaje"
              ? "Riesgo por operación (%)"
              : bp.riesgo === "dinero"
                ? "Importe"
                : "Lotes"
          }
          paso={0.01}
          valor={bp.riesgo_valor}
          cambiar={(v) => c({ riesgo_valor: v ?? 1 })}
        />
        <p className="gestion-suave">Kelly y Ryan Jones llegan como nodos en la fase 5 o 6.</p>
      </div>
    ),
  };
  return <>{paneles[id] ?? null}</>;
}

function mensaje(e: unknown): string {
  if (e instanceof ErrorApi && Array.isArray(e.detalle)) {
    return (e.detalle as { campo: string; mensaje: string }[])
      .map((d) => `${d.campo}: ${d.mensaje}`)
      .join(" · ");
  }
  return e instanceof Error ? e.message : String(e);
}

/** `/blueprint`: diseño por formulario, guiado (6 pasos) o avanzado (9), que termina en un grafo
 * igual al del lienzo, con la lista de control del último paso. */
export function PaginaBlueprint() {
  const [bp, setBp] = useState<Blueprint>(BLUEPRINT_INICIAL);
  const [paso, setPaso] = useState(0);
  const pasos = PASOS[bp.modo];
  const actual = pasos[Math.min(paso, pasos.length - 1)] ?? pasos[0];
  const diferido = useDiferido(bp, 300);
  const resultado = useQuery({
    queryKey: ["blueprint", diferido],
    queryFn: () => biblioteca.grafo(diferido),
    retry: false,
  });
  const c = (x: Partial<Blueprint>) => setBp((v) => ({ ...v, ...x }));
  return (
    <div className="gestion">
      <Navegacion titulo="Blueprint" />
      <section className="panel">
        <div className="gestion-fila">
          <Opciones
            titulo="Modo"
            valor={bp.modo}
            opciones={[
              ["guiado", "Guiado (6 pasos)"],
              ["avanzado", "Avanzado (9 pasos)"],
            ]}
            cambiar={(modo) => {
              setBp((v) => cambiarModo(v, modo));
              setPaso(0);
            }}
          />
        </div>
        <ol className="blueprint-pasos">
          {pasos.map(([id, titulo], i) => (
            <li key={id}>
              <button
                type="button"
                className={`blueprint-paso${i === paso ? " blueprint-paso-actual" : ""}`}
                onClick={() => setPaso(i)}
              >
                <span className="cifras">{i + 1}</span> {titulo}
              </button>
            </li>
          ))}
        </ol>
      </section>
      {actual && (
        <section className="panel">
          <h2 className="panel-titulo">{actual[1]}</h2>
          {actual[0] === "test" ? (
            <div className="blueprint-test">
              {resultado.data && (
                <>
                  <ul className="blueprint-lista">
                    {resultado.data.lista_de_control.map((p) => (
                      <li key={p.texto} className={`blueprint-${p.estado}`}>
                        <span>
                          {p.estado === "si" ? "Sí" : p.estado === "no" ? "No" : "Pendiente"}
                        </span>
                        {p.texto}
                        {p.detalle && <small className="gestion-suave"> {p.detalle}</small>}
                      </li>
                    ))}
                  </ul>
                  <p className="gestion-suave">
                    Grafo de {resultado.data.grafo.nodos.length} nodos, válido. La escalera
                    (backtest → validación → holdout → paridad → demo) empieza al guardarlo.
                  </p>
                  <Usar
                    sugerido={bp.nombre}
                    crear={(proy, n) => biblioteca.guardar(proy, { ...bp, nombre: n })}
                  />
                </>
              )}
            </div>
          ) : (
            <Paso id={actual[0]} bp={bp} c={c} />
          )}
          <div className="gestion-form blueprint-nav">
            <button
              type="button"
              className="herramienta"
              disabled={paso === 0}
              onClick={() => setPaso(paso - 1)}
            >
              Anterior
            </button>
            <button
              type="button"
              className="herramienta herramienta-principal"
              disabled={paso >= pasos.length - 1}
              onClick={() => setPaso(paso + 1)}
            >
              Siguiente
            </button>
          </div>
        </section>
      )}
      {resultado.isError && <Aviso nivel="error">{mensaje(resultado.error)}</Aviso>}
      <Pie />
    </div>
  );
}
