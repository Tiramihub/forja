import { useQuery } from "@tanstack/react-query";
import type { JSX } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { Aviso, Logo, useTema } from "../diseno";
import { api } from "../lienzo/api";
import { TIPOS_TRABAJO, versionDe } from "../lienzo/Trabajos";
import { NOMBRE_TIPO, tipoDeCarpeta, useCarpeta, type Carpeta, type TipoResultado } from "./datos";
import { Marco } from "./Marco";
import { PantallaBacktest } from "./PantallaBacktest";
import { PantallaBinaria, PantallaBinarias } from "./PantallaBinarias";
import { ListaCampanas, PantallaCampana } from "./PantallaCampana";
import { ListaSeguimientos, PantallaBroker, PantallaSeguimiento } from "./PantallaSeguimiento";
import { ListaFondeo, PantallaCarteraFondeo, PantallaFondeo } from "./PantallaFondeo";
import { PantallaPortafolio, PantallaPropFirm, PantallaVigilancia } from "./PantallaCartera";
import { PantallaEstres } from "./PantallaEstres";
import { PantallaGenoma } from "./PantallaGenoma";
import { PantallaMultiRegimen } from "./PantallaMultiRegimen";
import { PantallaExportacion } from "./PantallaExportacion";
import { PantallaLote } from "./PantallaLote";
import { PantallaOptimizacion } from "./PantallaOptimizacion";
import { PantallaParidad } from "./PantallaParidad";
import { PantallaEscaner, PantallaMercado } from "./PantallaMercado";
import { PantallaInversa, PantallaQuantLab } from "./PantallaQuantLab";
import { PantallaValidacion } from "./PantallaValidacion";
import "./resultados.css";

/** Cada tipo de resultado tiene su pantalla, en su propio fichero. */
const PANTALLAS: Record<TipoResultado, (p: { carpeta: Carpeta }) => JSX.Element> = {
  backtest: PantallaBacktest,
  optimizacion: PantallaOptimizacion,
  validacion: PantallaValidacion,
  lote: PantallaLote,
  estres: PantallaEstres,
  exportacion: PantallaExportacion,
  paridad: PantallaParidad,
  quantlab: PantallaQuantLab,
  inversa: PantallaInversa,
  mercado: PantallaMercado,
  escaner: PantallaEscaner,
  propfirm: PantallaPropFirm,
  portafolio: PantallaPortafolio,
  vigilancia: PantallaVigilancia,
  genoma: PantallaGenoma,
  multiregimen: PantallaMultiRegimen,
  campana: PantallaCampana,
  binarias: PantallaBinarias,
  binaria: PantallaBinaria,
  seguimiento: PantallaSeguimiento,
  broker: PantallaBroker,
  fondeo: PantallaFondeo,
  cartera_fondeo: PantallaCarteraFondeo,
};

/** `/resultados`: los últimos trabajos con resultado. */
function ListaResultados() {
  useTema();
  const lista = useQuery({
    queryKey: ["trabajos", "todos"],
    queryFn: () => api.trabajos(),
  });
  const hechos = (lista.data ?? []).filter(
    (t) => t.estado === "hecho" && typeof t.resultado?.carpeta === "string",
  );
  return (
    <div className="resultado">
      <header className="resultado-cabecera">
        <Link to="/lienzo" aria-label="Volver a Forja">
          <Logo />
        </Link>
        <h1>Resultados</h1>
      </header>
      {lista.isError && <Aviso nivel="error">Sin conexión con la API.</Aviso>}
      <ul className="resultado-lista">
        {hechos.map((t) => {
          const carpeta = String(t.resultado?.carpeta);
          const v = versionDe(t);
          return (
            <li key={t.id}>
              <Link to={`/resultados?ruta=${encodeURIComponent(carpeta)}`}>
                <b>{TIPOS_TRABAJO[t.tipo] ?? NOMBRE_TIPO[tipoDeCarpeta(carpeta)]}</b>
              </Link>
              {typeof t.opciones.data === "string" && <span>{t.opciones.data}</span>}
              {v !== null && <span className="paleta-marca">v{v}</span>}
              <span className="cifras resultado-fecha">
                {t.terminado?.slice(0, 16).replace("T", " ")}
              </span>
            </li>
          );
        })}
        {lista.data && !hechos.length && <li className="paleta-nota">Aún no hay resultados.</li>}
      </ul>
      <ListaCampanas />
      <ListaSeguimientos />
      <ListaFondeo />
      <p className="editor-pie-aviso">
        Resultados sobre datos pasados.
      </p>
    </div>
  );
}

/** `/resultados?ruta=resultados/…`: la pantalla del tipo de esa carpeta, dentro del marco común. */
export function PaginaResultado() {
  const [busqueda] = useSearchParams();
  const ruta = busqueda.get("ruta");
  const carpeta = useCarpeta(ruta);
  if (!ruta) return <ListaResultados />;
  if (carpeta.isError) {
    return (
      <div className="resultado">
        <Aviso nivel="error" titulo="No se puede abrir el resultado">
          {carpeta.error instanceof Error ? carpeta.error.message : String(carpeta.error)}
        </Aviso>
        <Link to="/resultados">Volver a los resultados</Link>
      </div>
    );
  }
  if (!carpeta.data) return <div className="resultado">Cargando el resultado…</div>;
  const tipo = tipoDeCarpeta(ruta);
  const Pantalla = PANTALLAS[tipo];
  return (
    <Marco tipo={tipo} carpeta={carpeta.data}>
      <Pantalla carpeta={carpeta.data} />
    </Marco>
  );
}
