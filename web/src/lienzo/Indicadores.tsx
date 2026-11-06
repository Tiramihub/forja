import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { nivelIndicador } from "../diseno";
import { api } from "./api";
import { canonicoLogica, type Grafo } from "./modelo";
import { useDiferido } from "./PanelSenales";
import { ESTILOS } from "./senales";

function cifra(pct: number): string {
  return `${Number.isInteger(pct) ? pct : pct.toFixed(1).replace(".", ",")} %`;
}

/** La barra superior del lienzo (§6): salud, riesgo por operación, régimen y estilo. Salen del
 * núcleo (`core/graph/salud.py`), no de la web. */
export function Indicadores({
  grafo,
  onElegir,
}: {
  grafo: Grafo;
  onElegir: (id: string) => void;
}) {
  const logica = useDiferido(canonicoLogica(grafo), 300);
  const [abierto, setAbierto] = useState(false);
  const q = useQuery({
    queryKey: ["salud", logica],
    queryFn: ({ signal }) => api.salud(grafo, signal),
    enabled: grafo.nodos.length > 0,
    placeholderData: keepPreviousData,
    retry: false,
  });
  const d = q.data;
  if (!d || !grafo.nodos.length) return <div className="barra-salud indicadores" />;
  const riesgo = d.riesgo.pct;
  return (
    <div className="barra-salud indicadores" aria-label="Estado del flujo">
      <button
        type="button"
        className="barra-dato indicador"
        aria-expanded={abierto}
        onClick={() => setAbierto((a) => !a)}
        title={`${d.salud.comprobaciones} comprobaciones: G01-G12 y la auditoría fija de §6`}
      >
        SALUD{" "}
        <b className={`cifras nivel-${nivelIndicador("salud", d.salud.pct)}`}>
          {cifra(d.salud.pct)}
        </b>
      </button>
      <span
        className="barra-dato"
        title={
          riesgo === null
            ? "Con lote fijo, el riesgo depende del precio y del stop: no se da"
            : "Capital en riesgo por operación, por el máximo de posiciones a la vez"
        }
      >
        RIESGO{" "}
        <b className={`cifras ${riesgo === null ? "" : `nivel-${nivelIndicador("riesgo", riesgo * 20)}`}`}>
          {riesgo === null ? "—" : cifra(riesgo)}
        </b>
      </span>
      <span className="barra-dato" title={d.regimen_aviso}>
        RÉGIMEN <b>{d.regimen ?? "sin clasificador"}</b>
      </span>
      <span className="barra-dato" title="Por el timeframe y la salida por tiempo">
        ESTILO <b>{ESTILOS[d.estilo] ?? d.estilo}</b>
      </span>
      {abierto && (
        <div className="indicadores-fallos" role="dialog" aria-label="Comprobaciones que fallan">
          {d.salud.fallos.length === 0 ? (
            <p className="prop-ayuda">Pasa las {d.salud.comprobaciones} comprobaciones.</p>
          ) : (
            <ul className="prop-errores">
              {d.salud.fallos.map((f, i) => (
                <li key={i}>
                  <b>{f.codigo}</b>{" "}
                  {f.nodo && (
                    <button
                      type="button"
                      className="prop-enlace-error"
                      onClick={() => {
                        onElegir(f.nodo ?? "");
                        setAbierto(false);
                      }}
                    >
                      {f.nodo}
                    </button>
                  )}{" "}
                  {f.mensaje}
                </li>
              ))}
            </ul>
          )}
        </div>
      )}
    </div>
  );
}
