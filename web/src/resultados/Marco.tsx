import { useQueryClient } from "@tanstack/react-query";
import { useState, type ReactNode } from "react";
import { Link } from "react-router-dom";
import { Aviso, Logo, useTema } from "../diseno";
import { api } from "../lienzo/api";
import {
  NOMBRE_TIPO,
  sinCostes,
  tiene,
  urlFichero,
  versionDeRuta,
  type Carpeta,
  type TipoResultado,
} from "./datos";
import "./resultados.css";

/** La estrategia del resultado: la versión guardada con la lógica que se lanzó (la liga la API),
 * «Nombre · vM» con su enlace al lienzo; si no hay ninguna, la de la ruta del manifiesto o el
 * nombre del fichero. */
function RefEstrategia({ ruta, versiones }: { ruta: string; versiones: Carpeta["versiones"] }) {
  const g = versiones?.[0];
  if (g) {
    return (
      <Link to={`/lienzo/${g.estrategia}?v=${g.numero}`}>
        {g.nombre} · v{g.numero}
      </Link>
    );
  }
  const v = versionDeRuta(ruta);
  if (v) {
    return (
      <Link to={`/lienzo/${v.estrategia}?v=${v.numero}`}>
        Estrategia {v.estrategia} · v{v.numero}
      </Link>
    );
  }
  return <>{ruta.split(/[\\/]/).filter(Boolean).at(-1) ?? ruta}</>;
}

/** Lo que lleva toda pantalla de resultados (§13 y plan de la Fase 4, §3): versión exacta de la
 * estrategia y dataset, pruebas de la familia, rojo si no hay costes, volver a ejecutar desde el
 * manifiesto, el reporte HTML y el aviso de que nada de esto promete rentabilidad. */
export function Marco({
  tipo,
  carpeta,
  children,
}: {
  tipo: TipoResultado;
  carpeta: Carpeta;
  children: ReactNode;
}) {
  const [tema, alternar] = useTema();
  const cliente = useQueryClient();
  const [repetido, setRepetido] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const m = carpeta.manifiesto;
  const repetir = async () => {
    setError(null);
    try {
      const t = await api.repetir(carpeta.carpeta);
      setRepetido(t.id);
      await cliente.invalidateQueries({ queryKey: ["trabajos"] });
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  };
  return (
    <div className="resultado">
      <header className="resultado-cabecera">
        <Link to="/proyectos" aria-label="Volver a Forja">
          <Logo />
        </Link>
        <h1>{NOMBRE_TIPO[tipo]}</h1>
        <div className="resultado-acciones">
          {tiene(carpeta, "reporte.html") && (
            <a
              className="herramienta"
              href={urlFichero(`${carpeta.carpeta}/reporte.html`)}
              target="_blank"
              rel="noreferrer"
            >
              Reporte HTML
            </a>
          )}
          {tiene(carpeta, "reporte.html") && (
            <a
              className="herramienta"
              href={`${urlFichero(`${carpeta.carpeta}/reporte.html`)}#imprimir`}
              target="_blank"
              rel="noreferrer"
              title="Abre el reporte y el diálogo de imprimir: elige «Guardar como PDF»"
            >
              PDF
            </a>
          )}
          {m && tipo !== "exportacion" && (
            <button type="button" className="herramienta" onClick={() => void repetir()}>
              Volver a ejecutar
            </button>
          )}
          <button type="button" className="herramienta" onClick={alternar}>
            {tema === "oscuro" ? "Tema claro" : "Tema oscuro"}
          </button>
        </div>
      </header>
      {m && (
        <dl className="resultado-ficha">
          <div>
            <dt>Estrategia</dt>
            <dd
              className="cifras"
              title={`${m.estrategia.ruta}
${m.estrategia.hash_completo}`}
            >
              <RefEstrategia ruta={m.estrategia.ruta} versiones={carpeta.versiones} /> ·{" "}
              {m.estrategia.hash_completo.slice(0, 10)}
            </dd>
          </div>
          <div>
            <dt>Datos</dt>
            <dd className="cifras" title={m.dataset.dataset_id}>
              {m.dataset.simbolo} {m.dataset.timeframe} · {m.dataset.desde.slice(0, 10)} a{" "}
              {m.dataset.hasta.slice(0, 10)} · dataset {m.dataset.dataset_id}
            </dd>
          </div>
          <div>
            <dt>Pruebas de la familia</dt>
            <dd className="cifras">{carpeta.pruebas_familia ?? "—"}</dd>
          </div>
          <div>
            <dt>Costes</dt>
            <dd>
              spread {m.costes.spread} · comisión {m.costes.comision} · slippage {m.costes.slippage}
            </dd>
          </div>
          <div>
            <dt>Motor</dt>
            <dd className="cifras">
              Forja {m.forja_version} · motor {m.motor_version} · semilla {m.semilla}
            </dd>
          </div>
        </dl>
      )}
      {sinCostes(m) && (
        <Aviso nivel="sinCostes">
          Este backtest no lleva comisión, spread ni slippage: no sirve para decidir nada.
        </Aviso>
      )}
      {carpeta.importado && (
        <Aviso nivel="advertencia" titulo="Resultado importado">
          Viene de otro almacén, con un proyecto en ZIP: su corte del holdout y su registro de
          pruebas pueden ser otros que los de aquí.
        </Aviso>
      )}
      {repetido && (
        <Aviso nivel="info">
          Vuelto a lanzar desde su manifiesto (trabajo {repetido.slice(0, 8)}). La repetición exacta
          no suma a la N.
        </Aviso>
      )}
      {error && <Aviso nivel="error">{error}</Aviso>}
      <main className="resultado-cuerpo">{children}</main>
      <footer className="resultado-pie">
        <span className="cifras">{carpeta.carpeta}</span>
        <span>Simulación sobre datos pasados: Forja no promete rentabilidad.</span>
      </footer>
    </div>
  );
}
