import { useState } from "react";
import { Aviso, Panel } from "../diseno";
import { tiene, urlFichero, useFichero, type Carpeta } from "./datos";

/** Vista mínima de un resultado mientras su pantalla propia no existe: el JSON principal y los
 * ficheros de la carpeta. Cada pantalla la sustituye por la suya (plan de la Fase 4, paso 6). */
export function Provisional({ carpeta, principal }: { carpeta: Carpeta; principal: string }) {
  const hay = tiene(carpeta, principal);
  const datos = useFichero<unknown>(carpeta.carpeta, principal, hay);
  const [abierto, setAbierto] = useState(false);
  return (
    <>
      <Aviso nivel="info">
        Esta pantalla aún es provisional: el reporte HTML tiene el detalle.
      </Aviso>
      <Panel titulo="Ficheros">
        <ul className="resultado-ficheros">
          {carpeta.ficheros.map((f) => (
            <li key={f.nombre}>
              <a
                href={urlFichero(`${carpeta.carpeta}/${f.nombre}`)}
                target="_blank"
                rel="noreferrer"
              >
                {f.nombre}
              </a>{" "}
              <span className="cifras">{(f.bytes / 1024).toFixed(1)} KB</span>
            </li>
          ))}
        </ul>
      </Panel>
      {hay && (
        <Panel
          titulo={principal}
          acciones={
            <button type="button" className="herramienta" onClick={() => setAbierto((a) => !a)}>
              {abierto ? "Ocultar" : "Ver"}
            </button>
          }
        >
          {abierto && <pre className="resultado-json">{JSON.stringify(datos.data, null, 2)}</pre>}
        </Panel>
      )}
    </>
  );
}
