import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Aviso, Panel } from "../diseno";
import { urlFichero, type Carpeta } from "./datos";
import { ficherosEa, lenguajeDe } from "./exportacion";
import "./estres.css";

const LINEAS_VISTA = 300;

function useTexto(ruta: string | null) {
  return useQuery({
    queryKey: ["texto", ruta],
    queryFn: async () => {
      const r = await fetch(urlFichero(ruta ?? ""));
      if (!r.ok) throw new Error(`la API respondió ${r.status}`);
      return r.text();
    },
    enabled: !!ruta,
    staleTime: Infinity,
  });
}

function kb(bytes: number): string {
  return `${(bytes / 1024).toFixed(1)} KB`;
}

/** Pantalla de exportación: el EA generado (código y compilado) y lo que falta para darlo por
 * bueno, que es la paridad con el Strategy Tester (§11). */
export function PantallaExportacion({ carpeta }: { carpeta: Carpeta }) {
  const f = ficherosEa(carpeta.ficheros);
  const lenguaje = f.codigo ? lenguajeDe(f.codigo.nombre) : null;
  const codigo = useTexto(f.codigo ? `${carpeta.carpeta}/${f.codigo.nombre}` : null);
  const registro = useTexto(f.registro ? `${carpeta.carpeta}/${f.registro.nombre}` : null);
  const [completo, setCompleto] = useState(false);
  const huella = carpeta.carpeta.split("/").filter(Boolean).at(-1)?.replace(/^ea-/, "") ?? "";

  if (!f.codigo) {
    return <Aviso nivel="error">Esta carpeta no tiene código .mq5 ni .mq4.</Aviso>;
  }
  const lineas = codigo.data?.split("\n") ?? [];
  const recortado = !completo && lineas.length > LINEAS_VISTA;
  const texto = recortado ? lineas.slice(0, LINEAS_VISTA).join("\n") : (codigo.data ?? "");

  return (
    <>
      <Aviso nivel="advertencia" titulo="Aún no es un EA para operar">
        Un EA generado no se da por bueno hasta pasar la paridad con el Strategy Tester (§11), y
        después una demo. Forja no promete rentabilidad.
      </Aviso>
      <Panel titulo="Qué se ha generado">
        <dl className="estres-ficha">
          <div>
            <dt>Lenguaje</dt>
            <dd>{lenguaje}</dd>
          </div>
          <div>
            <dt>Huella del grafo</dt>
            <dd className="cifras" title="Primeros 16 caracteres del hash completo del grafo">
              {huella}
            </dd>
          </div>
          <div>
            <dt>Código</dt>
            <dd className="cifras">
              {f.codigo.nombre} · {kb(f.codigo.bytes)}
            </dd>
          </div>
          <div>
            <dt>Compilado</dt>
            <dd>
              {f.compilado
                ? `${f.compilado.nombre} · ${kb(f.compilado.bytes)}`
                : lenguaje === "MQL4"
                  ? "No: compilar MQL4 pide el MetaEditor de MT4"
                  : "No se compiló"}
            </dd>
          </div>
        </dl>
        {f.compilado && (
          <p className="estres-nota">
            Compilado sin errores ni advertencias: Forja rechaza cualquier compilación con alguna de
            las dos.
          </p>
        )}
        <div className="estres-enlaces">
          <a
            className="herramienta"
            href={urlFichero(`${carpeta.carpeta}/${f.codigo.nombre}`)}
            download
          >
            Descargar {f.codigo.nombre}
          </a>
          {f.compilado && (
            <a
              className="herramienta"
              href={urlFichero(`${carpeta.carpeta}/${f.compilado.nombre}`)}
              download
            >
              Descargar {f.compilado.nombre}
            </a>
          )}
        </div>
      </Panel>
      {registro.data && (
        <Panel titulo="Registro de compilación">
          <pre className="estres-codigo">{registro.data}</pre>
        </Panel>
      )}
      <Panel
        titulo={`Código ${lenguaje}`}
        acciones={
          lineas.length > LINEAS_VISTA && (
            <button type="button" className="herramienta" onClick={() => setCompleto((c) => !c)}>
              {completo ? "Ver el principio" : `Ver las ${lineas.length} líneas`}
            </button>
          )
        }
      >
        {codigo.isError && <Aviso nivel="error">No se pudo leer el código.</Aviso>}
        {codigo.isPending && <p>Cargando el código…</p>}
        {codigo.data !== undefined && <pre className="estres-codigo">{texto}</pre>}
        {recortado && (
          <p className="estres-nota">
            Se muestran las primeras {LINEAS_VISTA} líneas de {lineas.length}.
          </p>
        )}
      </Panel>
      <Panel titulo="Siguiente paso">
        <p>
          La paridad compara las operaciones de este EA en el Strategy Tester de MT5 con las del
          motor sobre los mismos datos del bróker. Necesita el terminal de MT5 de este PC: se lanza
          con el botón Paridad del panel de trabajos del lienzo o con <code>forja paridad</code>.
        </p>
      </Panel>
    </>
  );
}
