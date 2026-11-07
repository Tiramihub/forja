import { Link } from "react-router-dom";
import { Aviso, ETIQUETA_VEREDICTO, InsigniaVeredicto, Panel, Tabla } from "../diseno";
import { tiene, useFichero, type Carpeta } from "./datos";
import { resumenLote, rutaResultado, type Lote, type Pareja } from "./validacion";

/** Validación en lote: una fila por pareja estrategia-activo, con su veredicto y el enlace a su
 * validación. Las parejas que fallaron salen con su error, no desaparecen. */
export function PantallaLote({ carpeta }: { carpeta: Carpeta }) {
  const lote = useFichero<Lote>(carpeta.carpeta, "lote.json", tiene(carpeta, "lote.json"));
  if (lote.isError) return <Aviso nivel="error">No se puede leer lote.json.</Aviso>;
  if (!lote.data) return <p>Cargando el lote…</p>;
  const { parejas, tf, estrategias, simbolos } = lote.data;
  const r = resumenLote(parejas);
  return (
    <>
      <Panel
        titulo={`${estrategias.length} estrategias × ${simbolos.length} activos ${
          tf ? `en ${tf}` : "con el timeframe de cada estrategia"
        }`}
      >
        <dl className="resultado-ficha">
          {(["robusto", "moderado", "fragil", "rechazado"] as const).map((v) => (
            <div key={v}>
              <dt>{ETIQUETA_VEREDICTO[v]}</dt>
              <dd className="cifras">{r[v]}</dd>
            </div>
          ))}
          <div>
            <dt>Con error</dt>
            <dd className="cifras">{r.error}</dd>
          </div>
        </dl>
        <p className="editor-pie-aviso">
          Cada pareja suma sus pruebas a la N de su familia: un lote grande encarece el veredicto de
          todas.
        </p>
      </Panel>
      <Panel titulo="Parejas">
        <Tabla
          filas={parejas}
          columnas={[
            {
              clave: "e",
              titulo: "Estrategia",
              celda: (p: Pareja) => p.estrategia,
            },
            { clave: "s", titulo: "Activo", celda: (p: Pareja) => p.simbolo },
            {
              clave: "v",
              titulo: "Veredicto",
              celda: (p: Pareja) =>
                p.veredicto ? (
                  <InsigniaVeredicto veredicto={p.veredicto} />
                ) : (
                  <span>Falló: {p.error}</span>
                ),
            },
            {
              clave: "m",
              titulo: "Motivos",
              celda: (p: Pareja) => p.motivos.join("; ") || "—",
            },
            {
              clave: "d",
              titulo: "Detalle",
              celda: (p: Pareja) =>
                p.carpeta ? <Link to={rutaResultado(p.carpeta)}>Abrir la validación</Link> : "—",
            },
          ]}
        />
      </Panel>
    </>
  );
}
