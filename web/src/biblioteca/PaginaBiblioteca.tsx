import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Aviso } from "../diseno";
import { Navegacion, Pie } from "../gestion/Navegacion";
import { api } from "../lienzo/api";
import { COMPATIBILIDAD, NOMBRE_REGIMEN, PERFILES } from "../lienzo/Indicadores";
import { biblioteca, type PlantillaResumen, type Propuesta } from "./api";
import { filtrarPlantillas, resumenReporte, type FiltroBiblioteca } from "./logica";
import { Usar } from "./Usar";
import "./biblioteca.css";

function Asistente() {
  const [estilo, setEstilo] = useState("intradia");
  const [simbolo, setSimbolo] = useState("XAUUSD");
  const [riesgo, setRiesgo] = useState("medio");
  const [propuesta, setPropuesta] = useState<Propuesta | null>(null);
  const [error, setError] = useState<string | null>(null);
  const simbolos = useQuery({ queryKey: ["simbolos"], queryFn: api.simbolos, staleTime: 60_000 });
  const conFicha = (simbolos.data ?? []).filter((s) => s.ficha).map((s) => s.simbolo);
  const proponer = () => {
    setError(null);
    biblioteca
      .asistente(estilo, simbolo, riesgo)
      .then(setPropuesta)
      .catch((x: unknown) => setError(x instanceof Error ? x.message : String(x)));
  };
  return (
    <section className="panel">
      <h2 className="panel-titulo">Asistente de inicio</h2>
      <div className="gestion-fila">
        <label className="gestion-campo">
          <span>Estilo</span>
          <select className="prop-campo" value={estilo} onChange={(e) => setEstilo(e.target.value)}>
            <option value="scalping">Scalping (M15)</option>
            <option value="intradia">Intradía (H1)</option>
            <option value="swing">Swing (H4)</option>
          </select>
        </label>
        <label className="gestion-campo">
          <span>Mercado</span>
          <input
            className="prop-campo"
            list="biblioteca-simbolos"
            value={simbolo}
            onChange={(e) => setSimbolo(e.target.value.toUpperCase())}
          />
          <datalist id="biblioteca-simbolos">
            {conFicha.map((s) => (
              <option key={s} value={s} />
            ))}
          </datalist>
        </label>
        <label className="gestion-campo">
          <span>Riesgo por operación</span>
          <select className="prop-campo" value={riesgo} onChange={(e) => setRiesgo(e.target.value)}>
            <option value="bajo">Bajo (0,5 %)</option>
            <option value="medio">Medio (1 %)</option>
            <option value="alto">Alto (2 %)</option>
          </select>
        </label>
        <button type="button" className="herramienta herramienta-principal" onClick={proponer}>
          Proponer
        </button>
      </div>
      {error && <Aviso nivel="error">{error}</Aviso>}
      {propuesta && (
        <div className="biblioteca-propuesta">
          <p>
            <b>{propuesta.blueprint.nombre}</b>: {propuesta.motivo}
            {propuesta.hurst !== null &&
              ` (H = ${propuesta.hurst.toFixed(2).replace(".", ",")}, sin el holdout)`}
            .
          </p>
          <Usar
            key={propuesta.blueprint.nombre}
            sugerido={propuesta.blueprint.nombre}
            crear={(p, n) => biblioteca.guardar(p, { ...propuesta.blueprint, nombre: n })}
          />
        </div>
      )}
    </section>
  );
}

function Tarjeta({
  p,
  abierta,
  alAbrir,
}: {
  p: PlantillaResumen;
  abierta: boolean;
  alAbrir: () => void;
}) {
  const detalle = useQuery({
    queryKey: ["biblioteca", "detalle", p.id],
    queryFn: () => biblioteca.detalle(p.id),
    enabled: abierta,
  });
  const reporte = resumenReporte(p.reporte);
  return (
    <article className={`panel biblioteca-tarjeta${abierta ? " biblioteca-tarjeta-abierta" : ""}`}>
      <header className="biblioteca-cabecera">
        <h3>{p.nombre}</h3>
        <span className={`biblioteca-perfil biblioteca-perfil-${p.perfil}`}>
          {PERFILES[p.perfil] ?? p.perfil}
        </span>
      </header>
      <p className="gestion-suave">{p.descripcion}</p>
      <p className="biblioteca-datos cifras">
        {p.simbolo ?? "—"} {p.timeframe} · {p.nodos} nodos
        {p.compatibilidad && COMPATIBILIDAD[p.compatibilidad] && (
          <span className={`biblioteca-compat biblioteca-compat-${p.compatibilidad}`}>
            {COMPATIBILIDAD[p.compatibilidad]}
          </span>
        )}
        {p.regimen && (
          <span
            className={`biblioteca-compat biblioteca-compat-${p.compat_regimen ?? "sin_lectura"}`}
            title="Régimen del activo al corte del holdout"
          >
            {NOMBRE_REGIMEN[p.regimen] ?? p.regimen}
            {p.compat_regimen && COMPATIBILIDAD[p.compat_regimen]
              ? ` (${COMPATIBILIDAD[p.compat_regimen]})`
              : ""}
          </span>
        )}
      </p>
      <p className="biblioteca-reporte">
        Validación sintética:{" "}
        <b className={reporte === "rechazado" ? "gestion-error" : undefined}>
          {reporte ?? "sin reporte"}
        </b>
      </p>
      <button type="button" className="prop-enlace" onClick={alAbrir}>
        {abierta ? "Cerrar" : "Ver el reporte y usarla"}
      </button>
      {abierta && detalle.data && (
        <div className="biblioteca-detalle">
          {detalle.data.reporte ? (
            <>
              {Object.entries(detalle.data.reporte.series).map(([serie, s]) => (
                <div key={serie}>
                  <b>{serie === "paseo" ? "Paseo aleatorio" : "Con deriva"}:</b>{" "}
                  {s.explicacion ?? s.error}
                </div>
              ))}
              <p className="gestion-suave">
                {detalle.data.reporte.datos}; registro {detalle.data.reporte.registro}; motor{" "}
                {detalle.data.reporte.motor}. {detalle.data.reporte.aviso}
              </p>
            </>
          ) : (
            <p className="gestion-suave">Aún sin reporte (scripts/reportes_plantillas.py).</p>
          )}
          <Usar sugerido={p.nombre} crear={(proy, n) => biblioteca.usar(p.id, proy, n)} />
        </div>
      )}
    </article>
  );
}

/** `/biblioteca`: las plantillas base y las de referencia, con su reporte de validación sobre
 * series sintéticas y su compatibilidad con el Hurst de un activo; y el asistente de inicio. */
export function PaginaBiblioteca() {
  const [simbolo, setSimbolo] = useState("");
  const [filtro, setFiltro] = useState<FiltroBiblioteca>({
    origen: "",
    perfil: "",
    compatibles: false,
  });
  const [abierta, setAbierta] = useState<string | null>(null);
  const lista = useQuery({
    queryKey: ["biblioteca", simbolo],
    queryFn: () => biblioteca.lista(simbolo || undefined),
  });
  const ps = filtrarPlantillas(lista.data ?? [], filtro);
  return (
    <div className="gestion">
      <Navegacion titulo="Biblioteca" />
      <Asistente />
      <section className="panel">
        <div className="gestion-fila">
          <select
            className="prop-campo"
            aria-label="Origen"
            value={filtro.origen}
            onChange={(e) =>
              setFiltro({ ...filtro, origen: e.target.value as FiltroBiblioteca["origen"] })
            }
          >
            <option value="">Todas</option>
            <option value="base">Plantillas base</option>
            <option value="referencia">Referencias de la paridad</option>
            <option value="fondeo">Fase 13 (fondeo)</option>
          </select>
          <select
            className="prop-campo"
            aria-label="Perfil"
            value={filtro.perfil}
            onChange={(e) =>
              setFiltro({ ...filtro, perfil: e.target.value as FiltroBiblioteca["perfil"] })
            }
          >
            <option value="">Cualquier perfil</option>
            <option value="tendencia">Tendencia</option>
            <option value="reversion">Reversión</option>
          </select>
          <input
            className="prop-campo"
            placeholder="Hurst de un activo (p. ej. XAUUSD)"
            aria-label="Activo para el Hurst"
            value={simbolo}
            onChange={(e) => setSimbolo(e.target.value.toUpperCase())}
          />
          <label className="gestion-check">
            <input
              type="checkbox"
              checked={filtro.compatibles}
              disabled={!simbolo}
              onChange={(e) => setFiltro({ ...filtro, compatibles: e.target.checked })}
            />
            Solo las que no van a contrapelo
          </label>
          <label className="gestion-check">
            <input
              type="checkbox"
              checked={!!filtro.regimen}
              disabled={!simbolo}
              onChange={(e) => setFiltro({ ...filtro, regimen: e.target.checked })}
            />
            Solo las que encajan con el régimen
          </label>
          <span className="gestion-suave cifras">{ps.length} plantillas</span>
        </div>
        <p className="gestion-suave">
          El régimen es el del activo en la última barra antes del corte del holdout, en el
          timeframe de cada plantilla. Ni la huella ni el régimen son un backtest: una plantilla «a
          favor» puede perder igual.
        </p>
      </section>
      {lista.isError && <Aviso nivel="error">{(lista.error as Error).message}</Aviso>}
      <div className="biblioteca-rejilla">
        {ps.map((p) => (
          <Tarjeta
            key={p.id}
            p={p}
            abierta={abierta === p.id}
            alAbrir={() => setAbierta(abierta === p.id ? null : p.id)}
          />
        ))}
      </div>
      <Pie />
    </div>
  );
}
