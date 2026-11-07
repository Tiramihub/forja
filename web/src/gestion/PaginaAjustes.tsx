import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { Aviso, Tabla, useTema } from "../diseno";
import { gestion, type Ajustes, type EstadoAjustes, type ModoSlippage } from "./api";
import { Navegacion, Pie } from "./Navegacion";
import "./gestion.css";

const MODOS: Record<ModoSlippage, string> = {
  spread: "Fracción del spread de la barra",
  fijo: "Puntos fijos",
  aleatorio: "Aleatorio hasta N puntos",
  atr: "Fracción del ATR",
};

const ORIGEN: Record<EstadoAjustes["mt5"]["origen"], string> = {
  entorno: "la fija la variable FORJA_MT5, que manda sobre este ajuste",
  ajustes: "de estos ajustes",
  por_defecto: "la de por defecto",
};

function Formulario({ estado }: { estado: EstadoAjustes }) {
  const cliente = useQueryClient();
  const [a, setA] = useState<Ajustes>(estado.ajustes);
  const [guardado, setGuardado] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const cambiar = (x: Partial<Ajustes>) => {
    setGuardado(false);
    setA((v) => ({ ...v, ...x }));
  };
  const guardar = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      const nuevo = await gestion.guardarAjustes(a);
      cliente.setQueryData(["ajustes"], nuevo);
      setGuardado(true);
    } catch (x) {
      setError(x instanceof Error ? x.message : String(x));
    }
  };
  const mt5 = estado.mt5;
  return (
    <form className="gestion-ajustes" onSubmit={(e) => void guardar(e)}>
      <section className="panel">
        <h2 className="panel-titulo">MetaTrader 5</h2>
        <label className="gestion-campo">
          <span>Carpeta del terminal</span>
          <input
            className="prop-campo"
            value={a.ruta_mt5 ?? ""}
            placeholder={mt5.origen === "ajustes" ? "" : mt5.ruta}
            disabled={mt5.origen === "entorno"}
            onChange={(e) => cambiar({ ruta_mt5: e.target.value.trim() ? e.target.value : null })}
          />
        </label>
        <p className="gestion-suave">
          En uso: <code>{mt5.ruta}</code> ({ORIGEN[mt5.origen]}).{" "}
          <span className={mt5.terminal ? "gestion-ok" : "gestion-error"}>
            {mt5.terminal ? "terminal64.exe está" : "no hay terminal64.exe"}
          </span>
          {" · "}
          <span className={mt5.metaeditor ? "gestion-ok" : "gestion-error"}>
            {mt5.metaeditor ? "MetaEditor64.exe está" : "no hay MetaEditor64.exe"}
          </span>
        </p>
        <p className="gestion-suave">
          Forja no guarda la cuenta ni la contraseña: siguen en el terminal.
        </p>
      </section>
      <section className="panel">
        <h2 className="panel-titulo">Costes por defecto de la interfaz</h2>
        <p className="gestion-suave">
          Son los que manda la interfaz al lanzar un backtest, como opciones explícitas: el CLI no
          cambia y cada manifiesto guarda los que se usaron. Los costes siempre están activos.
        </p>
        <div className="gestion-fila">
          <label className="gestion-campo">
            <span>Slippage</span>
            <select
              className="prop-campo"
              value={a.slippage}
              onChange={(e) =>
                cambiar({ slippage: e.target.value as ModoSlippage, slippage_valor: null })
              }
            >
              {(Object.keys(MODOS) as ModoSlippage[]).map((m) => (
                <option key={m} value={m}>
                  {MODOS[m]}
                </option>
              ))}
            </select>
          </label>
          <label className="gestion-campo">
            <span>Valor</span>
            <input
              className="prop-campo cifras"
              type="number"
              min={0}
              step="any"
              value={a.slippage_valor ?? ""}
              placeholder={String(estado.slippage_por_defecto[a.slippage])}
              onChange={(e) =>
                cambiar({ slippage_valor: e.target.value === "" ? null : Number(e.target.value) })
              }
            />
          </label>
          <label className="gestion-campo">
            <span>Capital</span>
            <input
              className="prop-campo cifras"
              type="number"
              min={1}
              step="any"
              value={a.capital}
              onChange={(e) => cambiar({ capital: Number(e.target.value) })}
            />
          </label>
        </div>
      </section>
      <div className="gestion-form">
        <button type="submit" className="herramienta herramienta-principal">
          Guardar ajustes
        </button>
        {guardado && <span className="gestion-ok">Guardado.</span>}
      </div>
      {error && <Aviso nivel="error">{error}</Aviso>}
    </form>
  );
}

/** `/ajustes`: ruta de MT5, costes por defecto de la interfaz y tema. */
export function PaginaAjustes() {
  const estado = useQuery({ queryKey: ["ajustes"], queryFn: gestion.ajustes });
  const [tema, alternar] = useTema();
  const costes = estado.data?.costes_por_clase;
  return (
    <div className="gestion">
      <Navegacion titulo="Ajustes" />
      {estado.isError && <Aviso nivel="error">{(estado.error as Error).message}</Aviso>}
      {estado.data?.error && (
        <Aviso nivel="advertencia" titulo="ajustes.json no es válido">
          {estado.data.error}. Se usan los de por defecto hasta que guardes otros.
        </Aviso>
      )}
      {estado.data && <Formulario estado={estado.data} />}
      <section className="panel">
        <h2 className="panel-titulo">Tema</h2>
        <p className="gestion-suave">Se guarda en este navegador.</p>
        <button type="button" className="herramienta" onClick={alternar}>
          {tema === "oscuro" ? "Pasar a tema claro" : "Pasar a tema oscuro"}
        </button>
      </section>
      {costes && (
        <section className="panel">
          <h2 className="panel-titulo">Costes por clase de mercado</h2>
          <p className="gestion-suave">
            Tabla <strong>{costes.estado}</strong>. Es la base de las fichas de los mercados
            descargados sin ficha del bróker; cada símbolo usa su ficha (pantalla de datos). Se
            cambia en el repositorio, con su revisión, no desde aquí.
          </p>
          <Tabla
            columnas={[
              { clave: "clase", titulo: "Clase", celda: ([k]) => k },
              ...["contrato", "comision", "comision_modo", "swap_modo"].map((c) => ({
                clave: c,
                titulo: c.replace("_", " "),
                celda: ([, v]: [string, Record<string, unknown>]) => String(v[c] ?? "—"),
              })),
            ]}
            filas={Object.entries(costes.clases)}
          />
        </section>
      )}
      <Pie />
    </div>
  );
}
